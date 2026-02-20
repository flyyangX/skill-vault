#!/usr/bin/env python3
"""
Compose multiple images into a new image using GrsAI Gemini-format endpoint.

This fills the "compose_images" capability similar to gemini-imagen, but works with GrsAI key.

Usage:
  python compose_images.py "instruction" output.png image1.png [image2.png ...]

Options:
  --model nano-banana-fast|nano-banana-pro|...
  --size 1K|2K|4K
  --aspect 16:9|...
"""

import argparse
import base64
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

from gemini_format import (
    call_stream_generate_content,
    extract_text_and_image_b64,
    get_default_gemini_format_model,
    inline_part_for_image_path,
    inline_part_for_image_url,
    try_parse_json_stream,
)


ASPECTS = ["1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9", "auto"]
SIZES = ["1K", "2K", "4K"]

try:
    from _grs_local_key import GRS_API_KEY as _LOCAL_GRS_API_KEY  # type: ignore
except Exception:
    _LOCAL_GRS_API_KEY = None  # type: ignore


def main() -> None:
    p = argparse.ArgumentParser(description="Compose images (GrsAI Gemini-format)")
    p.add_argument("instruction", help="How to combine the images")
    p.add_argument("output", help="Output image path")
    p.add_argument("images", nargs="+", help="Input images (up to 14), local path or http(s) URL")
    p.add_argument("--base-url", default=os.environ.get("GRS_BASE_URL", "https://grsai.dakka.com.cn"))
    p.add_argument("--model", default=(os.environ.get("GRS_GEMINI_MODEL") or get_default_gemini_format_model()))
    p.add_argument("--size", choices=SIZES, default=os.environ.get("IMAGE_SIZE", "2K"))
    p.add_argument("--aspect", choices=ASPECTS, default=os.environ.get("ASPECT_RATIO", "16:9"))
    p.add_argument("--retries", type=int, default=2, help="遇到 timeout 等错误时重试次数（默认 2）")
    args = p.parse_args()

    api_key = os.environ.get("GRS_API_KEY") or (str(_LOCAL_GRS_API_KEY).strip() if _LOCAL_GRS_API_KEY else None)
    if not api_key:
        print("Error: 未找到 GrsAI API Key（请在 _grs_local_key.py 或 GRS_API_KEY 中配置）", file=sys.stderr)
        sys.exit(1)

    if len(args.images) > 14:
        print("Error: maximum 14 reference images supported", file=sys.stderr)
        sys.exit(1)

    parts: List[Dict[str, Any]] = [{"text": args.instruction}]
    for img in args.images:
        s = img.strip()
        if s.startswith("http://") or s.startswith("https://"):
            parts.append(inline_part_for_image_url(s))
        else:
            pth = Path(s)
            if not pth.exists():
                print(f"Error: image not found: {pth}", file=sys.stderr)
                sys.exit(1)
            parts.append(inline_part_for_image_path(pth))

    payload: Dict[str, Any] = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"],
            "imageConfig": {"imageSize": args.size, "aspectRatio": args.aspect},
        },
    }

    last_snippet = ""
    for attempt in range(args.retries + 1):
        raw = call_stream_generate_content(base_url=args.base_url, model=args.model, payload=payload, api_key=api_key)
        objs = try_parse_json_stream(raw)
        text, img_b64 = extract_text_and_image_b64(objs)
        if img_b64:
            break
        last_snippet = raw[:1200].decode("utf-8", errors="replace")
        # 常见：返回文本提示 "gemini timeout... Please try again later"
        if text and "timeout" in text.lower() and attempt < args.retries:
            time.sleep(2 * (attempt + 1))
            continue
        if attempt < args.retries:
            time.sleep(2 * (attempt + 1))
            continue
        print("Error: no inline image data found. Response snippet:", file=sys.stderr)
        print(last_snippet, file=sys.stderr)
        sys.exit(1)

    out = Path(args.output)
    if out.parent and not out.parent.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(base64.b64decode(img_b64))
    print(f"✅ saved: {out}")


if __name__ == "__main__":
    main()

