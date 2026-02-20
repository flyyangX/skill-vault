#!/usr/bin/env python3
"""
VI Demo 视觉分析器
使用 GrsAI Gemini-format 接口解析 VI Demo 图片并输出结构化 JSON
"""

import base64
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

# Optional local key (personal use)
try:
    from _grs_local_key import GRS_API_KEY as _LOCAL_GRS_API_KEY
    from _grs_local_key import GRS_BASE_URL as _LOCAL_GRS_BASE_URL
except Exception:
    _LOCAL_GRS_API_KEY = None
    _LOCAL_GRS_BASE_URL = None


VISUAL_ANALYSIS_PROMPT = """
你是一位专业的 UI/UX 设计师和视觉系统分析专家。请分析这张 VI Demo 图片，提取以下结构化视觉特征：

1. 配色方案
   - 背景色（色值或描述，如 #F5F5DC 或"米色/奶油色"）
   - 主色（品牌主色）
   - 辅色（2-3个辅助颜色）
   - 强调色（用于突出重点）

2. 字体排版
   - 主标题字体风格（衬线体/无衬线体/手写体/几何体）
   - 主标题特征（粗细、大小、装饰性）
   - 副标题字体风格
   - 正文字体风格
   - 层级关系描述

3. 图形语言
   - 图标风格（线性/面性/粗描边卡通/扁平/其他）
   - 插画风格（扁平插画/轻3D/手绘/照片+贴纸/矢量插画/其他）
   - 形状特征（圆角大小/直角/胶囊形/贴纸感）
   - 描边粗细（无/细/中/粗）

4. 版式特征
   - 网格系统（12列/8列/自由网格）
   - 留白程度（大留白/中留白/紧凑）
   - 布局方式（居中对齐/左对齐/网格式/自由布局）
   - 元素间距（宽松/适中/紧密）

5. 整体气质
   - 用 3 个关键词描述（如：温暖、专业、活泼 / 科技感、商务、克制 / 亲子、教育、可爱）

请严格按照以下 JSON 格式输出，不要添加额外解释：
{
  "color_scheme": {
    "background": "色值或描述",
    "primary": "色值或描述",
    "secondary": ["色值1", "色值2"],
    "accent": "色值或描述"
  },
  "typography": {
    "h1_style": "字体风格",
    "h1_features": "特征描述",
    "h2_style": "字体风格",
    "body_style": "字体风格",
    "hierarchy": "层级关系描述"
  },
  "graphics": {
    "icon_style": "风格",
    "illustration_style": "风格",
    "shape_features": "特征",
    "stroke_weight": "粗细"
  },
  "layout": {
    "grid_system": "网格类型",
    "spacing": "留白程度",
    "alignment": "对齐方式",
    "element_spacing": "元素间距"
  },
  "tone": ["关键词1", "关键词2", "关键词3"]
}
""".strip()


def get_api_key() -> str:
    api_key = os.environ.get("GRS_API_KEY")
    if not api_key and isinstance(_LOCAL_GRS_API_KEY, str) and _LOCAL_GRS_API_KEY.strip():
        api_key = _LOCAL_GRS_API_KEY.strip()
    if not api_key:
        script_dir = Path(__file__).parent
        local_key_file = script_dir / "_grs_local_key.py"
        print("错误: 未找到 GrsAI API Key。", file=sys.stderr)
        print("请在以下任一位置配置：", file=sys.stderr)
        print(f"  1) 本地文件: {local_key_file}", file=sys.stderr)
        print("  2) 环境变量: export GRS_API_KEY='your-grsai-key'", file=sys.stderr)
        print("  3) .env 文件: GRS_API_KEY=your-grsai-key", file=sys.stderr)
        sys.exit(1)
    return api_key


def get_base_url() -> str:
    base_url = os.environ.get("GRS_BASE_URL")
    if not base_url and isinstance(_LOCAL_GRS_BASE_URL, str) and _LOCAL_GRS_BASE_URL.strip():
        base_url = _LOCAL_GRS_BASE_URL.strip()
    if not base_url:
        base_url = "https://grsai.dakka.com.cn"
    return base_url.rstrip("/")


def inline_part_for_image_path(path: Path) -> Dict[str, Any]:
    mime = mimetypes.guess_type(str(path))[0] or "image/png"
    data = base64.b64encode(path.read_bytes()).decode("utf-8")
    return {"inlineData": {"mimeType": mime, "data": data}}


def call_stream_generate_content(
    *, base_url: str, model: str, payload: Dict[str, Any], api_key: str, timeout_seconds: int = 180
) -> bytes:
    base_url = base_url.rstrip("/")
    url = f"{base_url}/v1beta/models/{model}:streamGenerateContent"
    body = json.dumps(payload).encode("utf-8")

    # Bearer
    try:
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403):
            raise
    except Exception:
        pass

    # x-goog-api-key
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403):
            raise

    # ?key=
    req = urllib.request.Request(
        f"{url}?key={api_key}",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
        return resp.read()


def _try_parse_json_stream(raw: bytes) -> List[Dict[str, Any]]:
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return []
    if text[0] in "{[":
        try:
            parsed = json.loads(text)
            if isinstance(parsed, list):
                return [x for x in parsed if isinstance(x, dict)]
            if isinstance(parsed, dict):
                return [parsed]
        except Exception:
            pass

    objs: List[Dict[str, Any]] = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("data:"):
            s = s[5:].strip()
        if not s or s == "[DONE]":
            continue
        try:
            parsed = json.loads(s)
            if isinstance(parsed, dict):
                objs.append(parsed)
            elif isinstance(parsed, list):
                objs.extend([x for x in parsed if isinstance(x, dict)])
        except Exception:
            continue
    return objs


def _extract_text(objs: List[Dict[str, Any]]) -> Optional[str]:
    for obj in objs:
        candidates = obj.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            continue
        cand = candidates[0] or {}
        content = cand.get("content") or {}
        parts = content.get("parts") or []
        if not isinstance(parts, list):
            continue
        for part in parts:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                return part["text"]
    return None


def _extract_json_from_text(text: str) -> Dict[str, Any]:
    text = text.strip()
    # 尝试从 ```json 代码块 提取
    if "```" in text:
        start_fence = text.find("```")
        end_fence = text.find("```", start_fence + 3)
        if end_fence > start_fence:
            fenced = text[start_fence + 3 : end_fence].strip()
            if fenced.lower().startswith("json"):
                fenced = fenced[4:].strip()
            if fenced.startswith("{") and fenced.endswith("}"):
                return json.loads(fenced)
    if text.startswith("{") and text.endswith("}"):
        return json.loads(text)
    # 尝试提取第一个 JSON 块
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return json.loads(text[start : end + 1])
    raise ValueError("未找到有效 JSON 内容")


def analyze_vi_demo(
    image_path: str,
    user_adjustments: Optional[str] = None,
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """分析 VI Demo 图片并返回结构化 JSON"""
    api_key = get_api_key()
    base_url = get_base_url()
    model = model or os.environ.get("GRS_GEMINI_MODEL", "nano-banana-pro")

    image_file = Path(image_path)
    if not image_file.exists():
        raise FileNotFoundError(f"VI Demo 图片不存在: {image_path}")

    prompt = VISUAL_ANALYSIS_PROMPT
    if user_adjustments:
        prompt += f"\n\n用户调整要求：{user_adjustments}"

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                    inline_part_for_image_path(image_file),
                ],
            }
        ],
        "generationConfig": {
            "responseModalities": ["TEXT"],
        },
    }

    raw = call_stream_generate_content(
        base_url=base_url,
        model=model,
        payload=payload,
        api_key=api_key,
    )
    objs = _try_parse_json_stream(raw)
    text = _extract_text(objs)
    if not text:
        snippet = raw[:1200].decode("utf-8", errors="replace")
        raise RuntimeError(f"未获取到文本输出，响应片段: {snippet}")

    return _extract_json_from_text(text)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="VI Demo 视觉分析器")
    parser.add_argument("image", help="VI Demo 图片路径")
    parser.add_argument("--adjust", help="用户调整指令（可选）")
    parser.add_argument("--model", help="Gemini-format 模型（默认: nano-banana-pro）")
    parser.add_argument("--output", help="输出 JSON 文件路径（可选）")

    args = parser.parse_args()
    result = analyze_vi_demo(args.image, user_adjustments=args.adjust, model=args.model)
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✅ 已输出: {args.output}")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))
