#!/usr/bin/env python3
"""
风格模板生成器
根据 VI Demo 分析结果生成 .md 风格模板
"""

import json
import re
from pathlib import Path
from typing import Any, Dict, Optional


def _slugify(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\u4e00-\u9fff]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text or "custom-style"


def _ensure_list(value) -> list:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value:
        return [value]
    return []


def generate_style_template(
    analysis: Dict[str, Any],
    project_name: str,
    output_dir: Optional[str] = None,
) -> str:
    """
    生成风格模板文件并返回路径
    """
    color = analysis.get("color_scheme", {})
    typo = analysis.get("typography", {})
    graphics = analysis.get("graphics", {})
    layout = analysis.get("layout", {})
    tone = _ensure_list(analysis.get("tone"))

    style_id = f"{_slugify(project_name)}-vi"
    output_dir = output_dir or str(Path(__file__).parent / "styles" / "custom")
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{style_id}.md"

    tone_text = "、".join(tone) if tone else "统一、克制、可读"
    secondary = color.get("secondary") or []
    if isinstance(secondary, list):
        secondary_text = "、".join(secondary) if secondary else "辅助色（可选）"
    else:
        secondary_text = str(secondary)

    content = f"""# {project_name} 品牌风格

## 风格ID
{style_id}

## 风格名称
{project_name} 品牌PPT风格

## 风格描述
整体气质：{tone_text}

## 基础提示词模板

你是一位专家级设计师，请生成16:9的演示文稿幻灯片。

**视觉风格与美术指导**
- 图标风格：{graphics.get('icon_style', '统一风格')}
- 插画风格：{graphics.get('illustration_style', '与品牌一致')}
- 形状特征：{graphics.get('shape_features', '圆角或直角按品牌调性')}
- 描边粗细：{graphics.get('stroke_weight', '中等')}

**配色方案**
- 背景：{color.get('background', '浅色背景')}
- 主色：{color.get('primary', '品牌主色')}
- 辅色：{secondary_text}
- 强调色：{color.get('accent', '强调色')}

**字体排版**
- 主标题：{typo.get('h1_style', '清晰易读')}，特征：{typo.get('h1_features', '突出层级')}
- 副标题：{typo.get('h2_style', '简洁清晰')}
- 正文：{typo.get('body_style', '高可读性')}
- 层级关系：{typo.get('hierarchy', '标题强对比，正文清晰')}

**版式特征**
- 网格系统：{layout.get('grid_system', '12列网格')}
- 留白程度：{layout.get('spacing', '中等留白')}
- 对齐方式：{layout.get('alignment', '左对齐')}
- 元素间距：{layout.get('element_spacing', '适中')}

## 页面类型模板

### 封面页模板
构图逻辑：主标题占据视觉中心，使用品牌主色和强调色，背景保持干净。顶部或侧边加入品牌风格装饰元素。
使用场景：PPT的第一页，展示标题和主题。

### 内容页模板
构图逻辑：使用网格系统组织内容，标题清晰，正文 3-6 条要点。配合品牌风格图标或小插画。
使用场景：展示核心观点、要点、内容章节等。

### 数据页模板
构图逻辑：使用简洁的图表形式呈现数据，配色符合品牌方案，避免复杂背景。
使用场景：展示数据、统计信息、对比分析、总结等。
"""

    out_path.write_text(content, encoding="utf-8")
    return str(out_path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="风格模板生成器")
    parser.add_argument("analysis_json", help="VI Demo 分析 JSON 文件路径")
    parser.add_argument("project_name", help="项目名称")
    parser.add_argument("--output-dir", help="输出目录（默认 styles/custom）")
    args = parser.parse_args()

    analysis = json.loads(Path(args.analysis_json).read_text(encoding="utf-8"))
    out = generate_style_template(analysis, args.project_name, args.output_dir)
    print(f"✅ 风格模板已生成: {out}")
