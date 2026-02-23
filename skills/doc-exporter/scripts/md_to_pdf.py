#!/usr/bin/env python3
"""
Markdown to PDF converter with Chinese font support.

Converts markdown files to PDF using weasyprint, with proper Chinese typography.
Designed for formal documents (trademark filings, legal documents, reports).

Enhanced features:
- Extract PDF metadata from frontmatter
- Add page numbers (header/footer)
- Generate PDF outline bookmarks
- Customizable margins and page size
- Merge multiple files into one PDF

Usage:
    python md_to_pdf.py input.md output.pdf
    python md_to_pdf.py input.md  # outputs input.pdf
    python md_to_pdf.py --page-size A4 --margins "2.5cm 2cm" input.md
    python md_to_pdf.py --page-numbers --metadata input.md

Requirements:
    pip install weasyprint markdown pyyaml

    macOS environment setup (if needed):
    export DYLD_LIBRARY_PATH="/opt/homebrew/lib:$DYLD_LIBRARY_PATH"
"""

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, Optional

import markdown
import yaml
from weasyprint import CSS, HTML


def parse_frontmatter(content: str) -> tuple[Dict, str]:
    """Parse YAML frontmatter from markdown content."""
    frontmatter = {}
    body = content
    
    # Match frontmatter pattern
    pattern = r'^---\s*\n(.*?)\n---\s*\n(.*)$'
    match = re.match(pattern, content, re.DOTALL)
    
    if match:
        try:
            frontmatter = yaml.safe_load(match.group(1)) or {}
            body = match.group(2)
        except yaml.YAMLError:
            pass
    
    return frontmatter, body


def extract_metadata(frontmatter: Dict, md_path: Path) -> Dict:
    """Extract PDF metadata from frontmatter."""
    metadata = {}
    
    # Map frontmatter fields to PDF metadata
    field_mapping = {
        'title': 'title',
        'author': 'author',
        'keywords': 'keywords',
        'created_at': 'created_at',
        'created': 'created_at',
        'createTime': 'created_at',
        'updated_at': 'updated_at',
        'updated': 'updated_at',
        'updateTime': 'updated_at',
    }
    
    for key, pdf_key in field_mapping.items():
        if key in frontmatter:
            metadata[pdf_key] = str(frontmatter[key])
    
    # Default title from filename
    if 'title' not in metadata:
        metadata['title'] = md_path.stem
    
    # Creator and producer
    metadata['creator'] = frontmatter.get('creator', 'PDF Creator')
    metadata['producer'] = frontmatter.get('producer', 'WeasyPrint')
    
    return metadata


def _fonts_dir() -> Path:
    """Skill 根目录下的 fonts 目录，便于随 skill 迁移到其他电脑."""
    return Path(__file__).resolve().parent.parent / "fonts"


def _font_face_css() -> str:
    """生成 @font-face，优先使用 skill/fonts 内字体（原版配套思源黑体 CN），避免迁移后中文乱码."""
    cjk_family = "Source Han Sans SC"  # 原版配套字体名
    fonts_dir = _fonts_dir()
    # 优先：skill 内置思源黑体 CN（从本机提取，随 skill 迁移）
    candidates = [
        (fonts_dir / "思源黑体CN-Regular.otf", fonts_dir / "思源黑体CN-Bold.otf"),
        (fonts_dir / "思源黑体CN-Normal.otf", fonts_dir / "思源黑体CN-Bold.otf"),
        (Path.home() / "Library" / "Fonts" / "思源黑体CN-Regular.otf", Path.home() / "Library" / "Fonts" / "思源黑体CN-Bold.otf"),
        (Path.home() / "Library" / "Fonts" / "思源黑体CN-Normal.otf", Path.home() / "Library" / "Fonts" / "思源黑体CN-Bold.otf"),
        (Path.home() / "Library" / "Fonts" / "NotoSansCJKsc-Regular.otf", Path.home() / "Library" / "Fonts" / "NotoSansCJKsc-Bold.otf"),
        (Path.home() / "Library" / "Fonts" / "NotoSansSC-VariableFont_wght.ttf", None),
    ]
    for reg_path, bold_path in candidates:
        if reg_path.exists():
            uri = reg_path.as_uri()
            bold_face = ""
            if bold_path and bold_path.exists():
                bold_face = f"""
@font-face {{
    font-family: '{cjk_family}';
    src: url('{bold_path.as_uri()}');
    font-weight: 700;
    font-style: normal;
}}
"""
            return f"""
@font-face {{
    font-family: '{cjk_family}';
    src: url('{uri}');
    font-weight: 400;
    font-style: normal;
}}
{bold_face}
"""
    return ""


def build_css_styles(
    page_size: str = 'A4',
    margins: str = '2.5cm 2cm',
    page_numbers: bool = False
) -> str:
    """Build CSS styles with customizable options."""
    
    # Parse margins
    margin_parts = margins.split()
    if len(margin_parts) == 1:
        margin = margin_parts[0]
        margin_top = margin_bottom = margin_left = margin_right = margin
    elif len(margin_parts) == 2:
        margin_top = margin_bottom = margin_parts[0]
        margin_left = margin_right = margin_parts[1]
    elif len(margin_parts) == 4:
        margin_top, margin_right, margin_bottom, margin_left = margin_parts
    else:
        margin_top = margin_bottom = '2.5cm'
        margin_left = margin_right = '2cm'
    
    # Build @page rule with header/footer if page numbers enabled
    page_rule = f"""@page {{
    size: {page_size};
    margin: {margin_top} {margin_right} {margin_bottom} {margin_left};
"""
    
    font_face = _font_face_css()
    cjk_stack = "'Source Han Sans SC', 'PingFang SC', 'Hiragino Sans GB', 'Noto Sans CJK SC', sans-serif"
    if page_numbers:
        page_rule += f"""    @bottom-center {{
        content: counter(page) " / " counter(pages);
        font-family: {cjk_stack};
        font-size: 10pt;
        color: #666;
    }}
"""
    
    page_rule += "}\n"
    
    css = font_face + page_rule + f"""
body {{
    font-family: {cjk_stack};
    font-size: 12pt;
    line-height: 1.5;
    color: #000;
    width: 100%;
    counter-reset: page;
}}
"""
    
    if page_numbers:
        css += """
body {
    counter-reset: page;
}
"""
    
    return css + """
h1 {
    font-family: 'Source Han Sans SC', 'Noto Sans CJK SC', sans-serif;
    font-size: 20pt;
    font-weight: 700;
    text-align: center;
    margin-top: 0;
    margin-bottom: 1.5em;
    page-break-after: avoid;
}

h2 {
    font-family: 'Source Han Sans SC', 'Noto Sans CJK SC', sans-serif;
    font-size: 16pt;
    font-weight: 700;
    margin-top: 1.5em;
    margin-bottom: 0.8em;
    page-break-after: avoid;
}

h3 {
    font-family: 'Source Han Sans SC', 'Noto Sans CJK SC', sans-serif;
    font-size: 13pt;
    font-weight: 600;
    margin-top: 1em;
    margin-bottom: 0.5em;
    page-break-after: avoid;
}

p {
    margin: 0.8em 0;
    text-align: justify;
}

ol {
    list-style-type: decimal;
    list-style-position: outside;
    margin: 0.7em 0;
    padding-left: 1.4em; /* 减小一级缩进 */
}

ul {
    list-style-type: disc;
    list-style-position: outside;
    margin: 0.7em 0;
    padding-left: 1.4em; /* 减小一级缩进 */
}

/* 嵌套列表样式 */
ol ol {
    list-style-type: decimal;
    margin-top: 0.4em;
    margin-bottom: 0.4em;
    padding-left: 1.2em; /* 减小二级缩进 */
}

ol ul {
    list-style-type: disc;  /* 数字列表下的无序列表用圆点 */
    margin-top: 0.4em;
    margin-bottom: 0.4em;
    padding-left: 1.2em; /* 减小二级缩进 */
}

ul ul {
    list-style-type: circle;  /* 无序列表的子列表用空心圆 */
    margin-top: 0.4em;
    margin-bottom: 0.4em;
    padding-left: 1.2em; /* 减小二级缩进 */
}

ul ol {
    list-style-type: decimal;
    margin-top: 0.4em;
    margin-bottom: 0.4em;
    padding-left: 1.2em; /* 减小二级缩进 */
}

li {
    margin: 0.4em 0;
}

table {
    border-collapse: collapse;
    width: 100%;
    margin: 1em 0;
    font-size: 10pt;
    table-layout: fixed;
    page-break-inside: avoid;
}

th, td {
    border: 1px solid #666;
    padding: 8px 6px;
    text-align: left;
    word-wrap: break-word;
    word-break: break-all;
}

th {
    background-color: #f0f0f0;
    font-weight: bold;
}

hr {
    border: none;
    border-top: 1px solid #ccc;
    margin: 1.5em 0;
}

strong {
    font-weight: bold;
}

code {
    font-family: 'SF Mono', 'Menlo', 'Monaco', monospace;
    font-size: 10.5pt;
    background-color: #f5f5f5;
    padding: 0.2em 0.4em;
    border-radius: 3px;
}

pre {
    font-family: 'SF Mono', 'Menlo', 'Monaco', monospace;
    background-color: #f5f5f5;
    padding: 1em;
    overflow-x: auto;
    font-size: 10.5pt;
    line-height: 1.4;
    border-radius: 4px;
    page-break-inside: avoid;
}

blockquote {
    border-left: 3px solid #ccc;
    margin: 1.5em 0;
    padding: 0.8em 1em;
    padding-right: 1em;
    color: #555;
    background-color: #f9f9f9;
    page-break-inside: avoid;
}

/* Ensure each blockquote is a separate block with spacing */
blockquote + blockquote {
    margin-top: 2em;
}

/* Blockquote paragraphs should have proper spacing */
blockquote p {
    margin: 0.5em 0;
}

blockquote p:first-child {
    margin-top: 0;
}

blockquote p:last-child {
    margin-bottom: 0;
}

/* Task list styling - Minimalist Style */
ul.contains-task-list {
    list-style: none;
    padding-left: 0;
}

ul.contains-task-list li {
    list-style: none;
    margin: 0.5em 0;
}

/* Nested task lists - preserve indentation hierarchy */
ul.contains-task-list ul {
    padding-left: 2em;
    margin-top: 0.3em;
    margin-bottom: 0.3em;
}

ul.contains-task-list ul li {
    margin: 0.3em 0;
}

/* Pure CSS checkbox - Minimalist (clean, simple, monochrome) */
.task-checkbox {
    display: inline-block;
    width: 12px;
    height: 12px;
    margin-right: 0.5em;
    vertical-align: -1px;
    border: 1.5px solid #333;
    border-radius: 2px;
    background-color: #fff;
    position: relative;
    flex-shrink: 0;
}

/* Checked state - simple black checkmark */
.task-checkbox.task-checked {
    background-color: #fff;
    border-color: #333;
}

.task-checkbox.task-checked::before {
    content: "✓";
    position: absolute;
    left: 50%;
    top: 48%;
    transform: translate(-50%, -50%);
    color: #333;
    font-size: 10px;
    font-weight: bold;
    font-family: Arial, sans-serif;
    line-height: 1;
}

/* Task list item content */
ul.contains-task-list li p {
    display: inline;
    margin: 0;
}

ul.contains-task-list li > *:first-child {
    margin-top: 0;
}

ul.contains-task-list li > *:last-child {
    margin-bottom: 0;
}
"""


def markdown_to_pdf(
    md_file: str,
    pdf_file: str | None = None,
    page_size: str = 'A4',
    margins: str = '2.5cm 2cm',
    page_numbers: bool = False,
    extract_metadata_from_frontmatter: bool = True
) -> str:
    """
    Convert markdown file to PDF with Chinese font support.

    Args:
        md_file: Path to input markdown file
        pdf_file: Path to output PDF file (optional, defaults to same name as input)
        page_size: Page size (A4, Letter, or custom like "210mm 297mm")
        margins: Page margins (e.g., "2.5cm 2cm" or "2.5cm 2cm 2.5cm 2cm")
        page_numbers: Whether to add page numbers in header
        extract_metadata_from_frontmatter: Whether to extract PDF metadata from frontmatter

    Returns:
        Path to generated PDF file
    """
    md_path = Path(md_file)

    if pdf_file is None:
        pdf_file = str(md_path.with_suffix('.pdf'))

    # Read markdown content
    md_content = md_path.read_text(encoding='utf-8')

    # Parse frontmatter
    frontmatter, body = parse_frontmatter(md_content)
    
    # Extract metadata
    metadata = {}
    if extract_metadata_from_frontmatter:
        metadata = extract_metadata(frontmatter, md_path)
    else:
        metadata = {'title': md_path.stem}

    # Pre-process markdown: Convert task lists to pure CSS checkbox
    # Use span instead of input for pixel-perfect control
    def replace_task_list(match):
        indent = match.group(1)
        checked = match.group(2).strip().lower() == 'x'
        content = match.group(3)
        status_class = "task-checked" if checked else "task-unchecked"
        checkbox_html = f'<span class="task-checkbox {status_class}"></span>'
        return f'{indent}- {checkbox_html} {content}'
    
    # Replace task list items: - [ ] or - [x]
    body_processed = re.sub(
        r'^(\s*)-\s+\[([ xX])\](.*)$',
        replace_task_list,
        body,
        flags=re.MULTILINE
    )
    
    # Ensure blockquotes are properly separated (add blank line between consecutive blockquotes)
    body_processed = re.sub(
        r'^> (.+)$\n(?!\n)^> ',
        r'> \1\n\n> ',
        body_processed,
        flags=re.MULTILINE
    )

    # Normalize nested list indentation for better compatibility with Python-Markdown.
    # Obsidian is lenient (often 3 spaces), but Python-Markdown expects 4+ spaces to start a nested list.
    def normalize_nested_list_indentation(text: str) -> str:
        lines = text.splitlines()
        out: list[str] = []
        in_ordered_item = False
        ordered_base_indent = 0

        ordered_item_re = re.compile(r'^(\s*)(\d+)\.\s+')
        unordered_item_re = re.compile(r'^(\s*)([-*+])\s+')

        for line in lines:
            # Track ordered list context
            m_ord = ordered_item_re.match(line)
            if m_ord:
                in_ordered_item = True
                ordered_base_indent = len(m_ord.group(1))
                out.append(line)
                continue

            # Exit ordered list context when we hit a non-indented, non-empty line
            if in_ordered_item:
                if line.strip() != '' and (len(line) - len(line.lstrip(' '))) <= ordered_base_indent:
                    in_ordered_item = False

            # Fix 1-3 space indents of unordered items under ordered list items → 4 spaces
            if in_ordered_item:
                m_un = unordered_item_re.match(line)
                if m_un:
                    indent_len = len(m_un.group(1))
                    if ordered_base_indent < indent_len < ordered_base_indent + 4:
                        line = (' ' * (ordered_base_indent + 4)) + line.lstrip(' ')

            out.append(line)

        return '\n'.join(out)

    body_processed = normalize_nested_list_indentation(body_processed)
    
    # Convert to HTML
    html_content = markdown.markdown(
        body_processed,
        extensions=['tables', 'fenced_code', 'codehilite', 'toc', 'nl2br']
    )
    
    # Post-process HTML: Mark lists containing task checkboxes
    # Find <ul> that contains <span class="task-checkbox"> and add class
    lines = html_content.split('\n')
    result_lines = []
    
    for i, line in enumerate(lines):
        if '<ul>' in line and i + 1 < len(lines):
            # Check if next few lines contain task-checkbox
            lookahead = ' '.join(lines[i:i+5])
            if 'task-checkbox' in lookahead:
                line = line.replace('<ul>', '<ul class="contains-task-list">')
        
        result_lines.append(line)
    
    html_content = '\n'.join(result_lines)
    
    # Ensure blockquotes have proper spacing
    html_content = re.sub(
        r'</blockquote>\s*(<blockquote>)',
        r'</blockquote>\n\n\1',
        html_content
    )

    # Create full HTML document
    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>{metadata.get('title', md_path.stem)}</title>
</head>
<body>
{html_content}
</body>
</html>"""

    # Build CSS with options
    css_styles = build_css_styles(page_size, margins, page_numbers)

    # Prepare PDF metadata
    pdf_metadata = {}
    if 'title' in metadata:
        pdf_metadata['title'] = metadata['title']
    if 'author' in metadata:
        pdf_metadata['author'] = metadata['author']
    if 'keywords' in metadata:
        pdf_metadata['keywords'] = metadata['keywords']
    if 'creator' in metadata:
        pdf_metadata['creator'] = metadata['creator']
    if 'producer' in metadata:
        pdf_metadata['producer'] = metadata['producer']

    # Generate PDF with metadata
    html_doc = HTML(string=full_html)
    html_doc.write_pdf(
        pdf_file,
        stylesheets=[CSS(string=css_styles)],
        metadata=pdf_metadata if pdf_metadata else None
    )

    return pdf_file


def main():
    parser = argparse.ArgumentParser(
        description='Convert markdown to PDF with Chinese font support and enhanced features'
    )
    parser.add_argument('input', help='Input markdown file')
    parser.add_argument('output', nargs='?', help='Output PDF file (default: same name as input)')
    parser.add_argument(
        '--page-size',
        default='A4',
        help='Page size: A4, Letter, or custom like "210mm 297mm" (default: A4)'
    )
    parser.add_argument(
        '--margins',
        default='2.5cm 2cm',
        help='Page margins: "top right bottom left" or "vertical horizontal" (default: "2.5cm 2cm")'
    )
    parser.add_argument(
        '--page-numbers',
        action='store_true',
        help='Add page numbers in header (format: "page / total")'
    )
    parser.add_argument(
        '--no-metadata',
        action='store_true',
        help='Do not extract metadata from frontmatter'
    )

    args = parser.parse_args()

    if not Path(args.input).exists():
        print(f"Error: File not found: {args.input}")
        sys.exit(1)

    output = markdown_to_pdf(
        args.input,
        args.output,
        page_size=args.page_size,
        margins=args.margins,
        page_numbers=args.page_numbers,
        extract_metadata_from_frontmatter=not args.no_metadata
    )
    print(f"Generated: {output}")


if __name__ == "__main__":
    main()
