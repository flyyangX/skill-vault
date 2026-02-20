#!/usr/bin/env python3
"""
内容规划模块
将原始内容（大纲/文档/要点）转换为 slides_plan JSON
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Optional


def _normalize_text(text: str) -> str:
    return text.strip().replace("\r\n", "\n")


def _clean_markdown(text: str) -> str:
    """
    清理 Markdown 格式标记，保留纯文本和基本列表
    """
    # 移除标题标记（# ## ###）
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)

    # 移除粗体/斜体标记（** __ * _）
    text = re.sub(r'\*\*(.*?)\*\*', r'\1', text)
    text = re.sub(r'__(.*?)__', r'\1', text)
    text = re.sub(r'\*(.*?)\*', r'\1', text)
    text = re.sub(r'_(.*?)_', r'\1', text)

    # 移除分隔线（--- *** ___）
    text = re.sub(r'^[\-\*_]{3,}$', '', text, flags=re.MULTILINE)

    # 移除多余空行
    text = re.sub(r'\n{3,}', '\n\n', text)

    return text.strip()


def _remove_duplicate_title(title: str, body_clean: str) -> str:
    """移除正文开头与标题重复的首行"""
    if not body_clean:
        return ""

    title_clean = _clean_markdown(title).strip()
    lines = body_clean.splitlines()

    idx = 0
    while idx < len(lines) and not lines[idx].strip():
        idx += 1

    if idx < len(lines) and lines[idx].strip() == title_clean:
        lines.pop(idx)
        if idx < len(lines) and not lines[idx].strip():
            lines.pop(idx)

    return "\n".join(lines).strip()


def _parse_markdown_by_page(md: str) -> List[Dict]:
    """
    解析形如 '## 第X页：标题' 的结构，生成 slides 列表
    """
    slides = []
    pattern = re.compile(r"^##\s*第(\d+)页[:：]?\s*(.*)$", re.MULTILINE)
    matches = list(pattern.finditer(md))
    if not matches:
        return []

    for idx, match in enumerate(matches):
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(md)
        slide_number = int(match.group(1))
        title = match.group(2).strip()
        body = md[start:end].strip()

        body_clean = _clean_markdown(body)
        body_clean = _remove_duplicate_title(title, body_clean)
        content = _clean_markdown(f"{title}\n\n{body_clean}")

        slides.append({
            "slide_number": slide_number,
            "page_type": "cover" if slide_number == 1 else "content",
            "content": content,
        })
    return slides


def _parse_markdown_by_heading(md: str) -> List[Dict]:
    """
    通用解析：按一级/二级标题分块
    """
    blocks = re.split(r"\n(?=# )", md)
    slides = []
    slide_number = 1
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        lines = block.splitlines()
        title = lines[0].lstrip("#").strip()
        body = "\n".join(lines[1:]).strip()
        # 清理 Markdown 格式标记
        content = _clean_markdown(f"{title}\n\n{body}")
        slides.append({
            "slide_number": slide_number,
            "page_type": "cover" if slide_number == 1 else "content",
            "content": content,
        })
        slide_number += 1
    return slides


def plan_from_markdown(markdown_text: str, title: Optional[str] = None) -> Dict:
    md = _normalize_text(markdown_text)
    slides = _parse_markdown_by_page(md)
    if not slides:
        slides = _parse_markdown_by_heading(md)
    total = len(slides)
    return {
        "title": title or "未命名演示",
        "total_slides": total,
        "slides": slides,
    }


def plan_from_markdown_file(path: str) -> Dict:
    text = Path(path).read_text(encoding="utf-8")
    return plan_from_markdown(text, title=Path(path).stem)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="内容规划模块")
    parser.add_argument("markdown_file", help="Markdown 文件路径")
    parser.add_argument("--output", help="输出 JSON 路径（可选）")
    args = parser.parse_args()

    plan = plan_from_markdown_file(args.markdown_file)
    if args.output:
        Path(args.output).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✅ 已输出: {args.output}")
    else:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
