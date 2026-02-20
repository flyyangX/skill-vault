#!/usr/bin/env python3
"""
Convert Obsidian/Markdown to Word (.docx) using Pandoc.

Features:
- Supports single-file export and multi-file merge (in order)
- Basic Obsidian wikilink normalization: [[note|text]] -> text, [[note]] -> note
- Basic embed normalization: ![[image.png]] -> ![](image.png)
- Preserves YAML frontmatter (Pandoc can read metadata blocks)

Requires:
- pandoc (recommended via Homebrew: brew install pandoc)
"""

from __future__ import annotations

import argparse
import io
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List


def normalize_obsidian_markdown(md: str) -> str:
    """
    Normalize a subset of Obsidian-flavored markdown to Pandoc-friendly markdown.
    This is intentionally conservative: keep content, avoid breaking structure.
    """
    # Remove YAML frontmatter (--- ... ---) at the beginning of the file
    md = re.sub(r'^---\s*\n.*?\n---\s*\n', '', md, flags=re.DOTALL)
    
    # ![[path/to/image.png]] -> ![](path/to/image.png)
    md = re.sub(r'!\[\[([^\]]+?)\]\]', r'![](\1)', md)

    # [[note|text]] -> text
    md = re.sub(r'\[\[([^\]\|]+)\|([^\]]+)\]\]', r'\2', md)
    # [[note]] -> note
    md = re.sub(r'\[\[([^\]]+)\]\]', r'\1', md)

    return md


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def w_tag(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def set_rfonts(rpr: ET.Element, *, ascii_font: str, east_asia_font: str) -> None:
    rfonts = rpr.find(w_tag("rFonts"))
    if rfonts is None:
        rfonts = ET.SubElement(rpr, w_tag("rFonts"))
    rfonts.set(w_tag("ascii"), ascii_font)
    rfonts.set(w_tag("hAnsi"), ascii_font)
    rfonts.set(w_tag("cs"), ascii_font)
    rfonts.set(w_tag("eastAsia"), east_asia_font)
    # Remove theme-based font bindings so explicit fonts take effect
    for k in list(rfonts.attrib.keys()):
        local = k.split("}", 1)[1] if "}" in k else k
        l = local.lower()
        if l.endswith("theme") or l in {"cstheme"}:
            del rfonts.attrib[k]


def ensure_color(rpr: ET.Element, *, hex_rgb: str = "000000") -> None:
    color = rpr.find(w_tag("color"))
    if color is None:
        color = ET.SubElement(rpr, w_tag("color"))
    color.set(w_tag("val"), hex_rgb)
    # Remove theme-based color bindings so explicit black takes effect
    for k in list(color.attrib.keys()):
        local = k.split("}", 1)[1] if "}" in k else k
        l = local.lower()
        if l in {"themecolor", "themetint", "themeshade"}:
            del color.attrib[k]


def ensure_justification(ppr: ET.Element, *, jc: str) -> None:
    j = ppr.find(w_tag("jc"))
    if j is None:
        j = ET.SubElement(ppr, w_tag("jc"))
    j.set(w_tag("val"), jc)

def ensure_bold(rpr: ET.Element, *, enabled: bool = True) -> None:
    b = rpr.find(w_tag("b"))
    if b is None:
        b = ET.SubElement(rpr, w_tag("b"))
    b.set(w_tag("val"), "1" if enabled else "0")

    bcs = rpr.find(w_tag("bCs"))
    if bcs is None:
        bcs = ET.SubElement(rpr, w_tag("bCs"))
    bcs.set(w_tag("val"), "1" if enabled else "0")


def ensure_ppr_spacing(ppr: ET.Element, *, line_twips: int, after_twips: int, before_twips: int) -> None:
    spacing = ppr.find(w_tag("spacing"))
    if spacing is None:
        spacing = ET.SubElement(ppr, w_tag("spacing"))
    spacing.set(w_tag("before"), str(before_twips))
    spacing.set(w_tag("after"), str(after_twips))
    spacing.set(w_tag("line"), str(line_twips))
    spacing.set(w_tag("lineRule"), "auto")


def apply_typography_to_styles_xml(
    styles_xml: bytes,
    *,
    body_ascii: str,
    body_east_asia: str,
    heading_ascii: str,
    heading_east_asia: str,
    mono_ascii: str,
    line_twips: int,
    para_after_twips: int,
    para_before_twips: int,
) -> bytes:
    """
    Patch word/styles.xml:
    - Set doc defaults font (ASCII + EastAsia)
    - Set Normal / Heading 1-3 / code fonts
    - Set paragraph line-height and spacing to match PDF style
    """
    ET.register_namespace("w", W_NS)
    root = ET.fromstring(styles_xml)

    # docDefaults
    doc_defaults = root.find(w_tag("docDefaults"))
    if doc_defaults is None:
        doc_defaults = ET.SubElement(root, w_tag("docDefaults"))

    rpr_default = doc_defaults.find(w_tag("rPrDefault"))
    if rpr_default is None:
        rpr_default = ET.SubElement(doc_defaults, w_tag("rPrDefault"))
    rpr = rpr_default.find(w_tag("rPr"))
    if rpr is None:
        rpr = ET.SubElement(rpr_default, w_tag("rPr"))
    set_rfonts(rpr, ascii_font=body_ascii, east_asia_font=body_east_asia)
    ensure_color(rpr, hex_rgb="000000")

    ppr_default = doc_defaults.find(w_tag("pPrDefault"))
    if ppr_default is None:
        ppr_default = ET.SubElement(doc_defaults, w_tag("pPrDefault"))
    ppr = ppr_default.find(w_tag("pPr"))
    if ppr is None:
        ppr = ET.SubElement(ppr_default, w_tag("pPr"))
    ensure_ppr_spacing(ppr, line_twips=line_twips, after_twips=para_after_twips, before_twips=para_before_twips)

    # Helper to patch a style by its styleId
    def patch_style(
        style_id: str,
        *,
        ascii_font: str,
        east_asia_font: str,
        set_spacing: bool = False,
        force_black: bool = True,
        justify: str | None = None,
        bold: bool | None = None,
    ) -> None:
        for st in root.findall(w_tag("style")):
            if st.get(w_tag("styleId")) != style_id:
                continue
            st_rpr = st.find(w_tag("rPr"))
            if st_rpr is None:
                st_rpr = ET.SubElement(st, w_tag("rPr"))
            set_rfonts(st_rpr, ascii_font=ascii_font, east_asia_font=east_asia_font)
            if force_black:
                ensure_color(st_rpr, hex_rgb="000000")
            if bold is not None:
                ensure_bold(st_rpr, enabled=bold)

            if set_spacing:
                st_ppr = st.find(w_tag("pPr"))
                if st_ppr is None:
                    st_ppr = ET.SubElement(st, w_tag("pPr"))
                ensure_ppr_spacing(
                    st_ppr,
                    line_twips=line_twips,
                    after_twips=para_after_twips,
                    before_twips=para_before_twips,
                )
                if justify is not None:
                    ensure_justification(st_ppr, jc=justify)
            break

    # Typical Word styleIds (Pandoc generally maps to these)
    patch_style("Normal", ascii_font=body_ascii, east_asia_font=body_east_asia, set_spacing=True, justify="left")
    patch_style("Heading1", ascii_font=heading_ascii, east_asia_font=heading_east_asia, set_spacing=True, justify="center", bold=True)
    patch_style("Heading2", ascii_font=heading_ascii, east_asia_font=heading_east_asia, set_spacing=True, justify="left", bold=True)
    patch_style("Heading3", ascii_font=heading_ascii, east_asia_font=heading_east_asia, set_spacing=True, justify="left", bold=True)

    # Common code styles (best-effort)
    for code_style in ("Code", "VerbatimChar", "Hyperlink"):
        patch_style(code_style, ascii_font=mono_ascii, east_asia_font=body_east_asia, set_spacing=False, force_black=True)

    buf = io.BytesIO()
    tree = ET.ElementTree(root)
    tree.write(buf, encoding="utf-8", xml_declaration=True)
    return buf.getvalue()


def apply_compact_list_indent_to_numbering_xml(
    numbering_xml: bytes,
    *,
    level0_left: int,
    level0_hanging: int,
    level1_left: int,
    level1_hanging: int,
) -> bytes:
    """
    Patch word/numbering.xml:
    - Compact list indents so it visually matches PDF more closely.
    This modifies all abstract numbering definitions (bullets + ordered lists).
    """
    ET.register_namespace("w", W_NS)
    root = ET.fromstring(numbering_xml)

    def set_lvl_indent(lvl: ET.Element, left: int, hanging: int) -> None:
        ppr = lvl.find(w_tag("pPr"))
        if ppr is None:
            ppr = ET.SubElement(lvl, w_tag("pPr"))
        ind = ppr.find(w_tag("ind"))
        if ind is None:
            ind = ET.SubElement(ppr, w_tag("ind"))
        ind.set(w_tag("left"), str(left))
        ind.set(w_tag("hanging"), str(hanging))

    # For each abstractNum, patch first two levels
    for abs_num in root.findall(w_tag("abstractNum")):
        for lvl in abs_num.findall(w_tag("lvl")):
            ilvl = lvl.get(w_tag("ilvl"))
            if ilvl == "0":
                set_lvl_indent(lvl, left=level0_left, hanging=level0_hanging)
            elif ilvl == "1":
                set_lvl_indent(lvl, left=level1_left, hanging=level1_hanging)

    buf = io.BytesIO()
    ET.ElementTree(root).write(buf, encoding="utf-8", xml_declaration=True)
    return buf.getvalue()


def restyle_docx(
    docx_path: Path,
    *,
    preset: str,
    line_height: float,
) -> None:
    """
    Restyle the generated docx in-place to align with our PDF typography:
    - Fonts (ASCII + EastAsia)
    - Line height and paragraph spacing
    - List indentation compacting
    """
    # Presets aligned to our PDF choices
    if preset == "sfpro":
        body_ascii = "SF Pro Text"
        heading_ascii = "SF Pro Display"
        east_asia = "PingFang SC"
    elif preset == "sourcehan":
        body_ascii = "Source Han Sans SC"
        heading_ascii = "Source Han Sans SC"
        east_asia = "Source Han Sans SC"
    else:
        raise ValueError(f"Unknown preset: {preset}")

    mono_ascii = "SF Mono"

    # Word line height (auto): single=240, 1.5=360, 1.4=336...
    # User preference: no extra paragraph spacing; keep line spacing tight.
    line_twips = int(round(240 * line_height))
    para_after_twips = 0
    para_before_twips = 0

    # Compact list indent (twips). 1cm≈567 twips.
    level0_left = 510  # ~0.9cm
    level0_hanging = 255  # ~0.45cm
    level1_left = 765  # ~1.35cm
    level1_hanging = 255

    # Rewrite docx zip
    with zipfile.ZipFile(docx_path, "r") as zin:
        items = {info.filename: zin.read(info.filename) for info in zin.infolist()}

    if "word/styles.xml" in items:
        items["word/styles.xml"] = apply_typography_to_styles_xml(
            items["word/styles.xml"],
            body_ascii=body_ascii,
            body_east_asia=east_asia,
            heading_ascii=heading_ascii,
            heading_east_asia=east_asia,
            mono_ascii=mono_ascii,
            line_twips=line_twips,
            para_after_twips=para_after_twips,
            para_before_twips=para_before_twips,
        )

    if "word/numbering.xml" in items:
        items["word/numbering.xml"] = apply_compact_list_indent_to_numbering_xml(
            items["word/numbering.xml"],
            level0_left=level0_left,
            level0_hanging=level0_hanging,
            level1_left=level1_left,
            level1_hanging=level1_hanging,
        )

    with zipfile.ZipFile(docx_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        for name, data in items.items():
            zout.writestr(name, data)


def ensure_pandoc() -> str:
    pandoc = shutil.which("pandoc")
    if pandoc:
        return pandoc

    msg = (
        "Error: pandoc 未安装，无法导出 .docx。\n\n"
        "macOS 安装命令：\n"
        "  brew install pandoc\n"
    )
    print(msg, file=sys.stderr)
    raise SystemExit(1)


def build_resource_path(inputs: List[Path]) -> str:
    dirs = []
    for p in inputs:
        d = str(p.parent.resolve())
        if d not in dirs:
            dirs.append(d)
    # Pandoc uses ':' as path separator on macOS
    return ":".join(dirs)


def convert_to_docx(inputs: List[Path], output: Path, reference_doc: Path | None) -> None:
    pandoc = ensure_pandoc()

    tmp_files: List[Path] = []
    try:
        # Preprocess each file into a temp markdown file
        for p in inputs:
            raw = p.read_text(encoding="utf-8")
            normalized = normalize_obsidian_markdown(raw)

            tmp = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8")
            tmp.write(normalized)
            tmp.flush()
            tmp.close()
            tmp_files.append(Path(tmp.name))

        cmd = [
            pandoc,
            "--from=markdown+yaml_metadata_block+task_lists",
            "--to=docx",
            f"--resource-path={build_resource_path(inputs)}",
            "--wrap=preserve",
            "-o",
            str(output),
        ]

        if reference_doc is not None:
            cmd += ["--reference-doc", str(reference_doc)]

        cmd += [str(p) for p in tmp_files]

        subprocess.run(cmd, check=True)

    finally:
        for p in tmp_files:
            try:
                p.unlink(missing_ok=True)  # py3.8+ compatible on mac? (py3.11+ yes)
            except TypeError:
                # For older Python
                if p.exists():
                    p.unlink()


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Markdown to Word (.docx) via Pandoc")
    parser.add_argument(
        "inputs",
        nargs="+",
        help="Input markdown files followed by output.docx as the last argument",
    )
    parser.add_argument(
        "--reference-doc",
        help="Optional reference docx to control Word styles (Pandoc --reference-doc)",
    )
    parser.add_argument(
        "--preset",
        choices=["sfpro", "sourcehan"],
        default="sourcehan",
        help="字体预设：sfpro(=SF Pro + PingFang) / sourcehan(=思源黑体)。默认 sourcehan。",
    )
    parser.add_argument(
        "--line-height",
        type=float,
        default=1.0,
        help="行高倍数（Word 自动行高），默认 1.0（更紧凑）。",
    )

    args = parser.parse_args()

    if len(args.inputs) < 2:
        print("Error: 需要至少提供 1 个输入 md 和 1 个输出 docx", file=sys.stderr)
        raise SystemExit(2)

    *in_files, out_file = args.inputs
    inputs = [Path(p) for p in in_files]
    output = Path(out_file)

    for p in inputs:
        if not p.exists():
            print(f"Error: 输入文件不存在：{p}", file=sys.stderr)
            raise SystemExit(2)
        if p.suffix.lower() not in {".md", ".markdown"}:
            print(f"Error: 仅支持 .md/.markdown：{p}", file=sys.stderr)
            raise SystemExit(2)

    if output.suffix.lower() != ".docx":
        print("Error: 输出必须是 .docx 文件", file=sys.stderr)
        raise SystemExit(2)

    reference_doc = Path(args.reference_doc) if args.reference_doc else None
    if reference_doc is not None and not reference_doc.exists():
        print(f"Error: reference-doc 不存在：{reference_doc}", file=sys.stderr)
        raise SystemExit(2)

    convert_to_docx(inputs, output, reference_doc)
    # If user didn't supply a reference doc, restyle to match our PDF typography more closely.
    if reference_doc is None:
        restyle_docx(output, preset=args.preset, line_height=args.line_height)
    print(f"Generated: {output}")


if __name__ == "__main__":
    main()

