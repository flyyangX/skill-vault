#!/usr/bin/env python3
"""
Interactive multi-turn image refinement via GrsAI Gemini-format endpoint.

This fills the "multi_turn_chat" capability similar to gemini-imagen, but works with GrsAI key.

Usage:
  python multi_turn_chat.py --output-dir ./out --model nano-banana-fast --size 2K --aspect 16:9

Commands:
  /save [filename]
  /load <path>
  /clear
  /quit
"""

import argparse
import base64
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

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


class ImageChatGrs:
    def __init__(self, base_url: str, api_key: str, model: str, image_size: str, aspect_ratio: str, output_dir: Path):
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.image_size = image_size
        self.aspect_ratio = aspect_ratio
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.history: List[Dict[str, Any]] = []
        self.current_image: Optional[str] = None  # path or url string
        self.last_image_bytes: Optional[bytes] = None
        self.image_count = 0

    def clear(self):
        self.history = []
        self.current_image = None
        self.last_image_bytes = None
        self.image_count = 0

    def load_image(self, path_or_url: str):
        s = path_or_url.strip()
        if s.startswith("http://") or s.startswith("https://"):
            self.current_image = s
            return
        p = Path(s)
        if not p.exists():
            raise FileNotFoundError(str(p))
        self.current_image = str(p)

    def save_image(self, filename: Optional[str] = None) -> Optional[Path]:
        if not self.last_image_bytes:
            return None
        if not filename:
            self.image_count += 1
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"image_{ts}_{self.image_count}.png"
        out = self.output_dir / filename
        out.write_bytes(self.last_image_bytes)
        return out

    def send(self, message: str) -> Tuple[Optional[str], Optional[Path]]:
        parts: List[Dict[str, Any]] = []
        if message:
            parts.append({"text": message})

        if self.current_image:
            s = self.current_image
            if s.startswith("http://") or s.startswith("https://"):
                parts.append(inline_part_for_image_url(s))
            else:
                parts.append(inline_part_for_image_path(Path(s)))

        if not parts:
            return None, None

        self.history.append({"role": "user", "parts": parts})

        payload: Dict[str, Any] = {
            "contents": self.history,
            "generationConfig": {
                "responseModalities": ["TEXT", "IMAGE"],
                "imageConfig": {"imageSize": self.image_size, "aspectRatio": self.aspect_ratio},
            },
        }

        raw = call_stream_generate_content(base_url=self.base_url, model=self.model, payload=payload, api_key=self.api_key)
        objs = try_parse_json_stream(raw)
        text, img_b64 = extract_text_and_image_b64(objs)

        # append model response (best-effort)
        model_parts: List[Dict[str, Any]] = []
        if text:
            model_parts.append({"text": text})
        if img_b64:
            model_parts.append({"inlineData": {"mimeType": "image/png", "data": img_b64}})
        if model_parts:
            self.history.append({"role": "model", "parts": model_parts})

        saved_path: Optional[Path] = None
        if img_b64:
            self.last_image_bytes = base64.b64decode(img_b64)
            saved_path = self.save_image()

        return text, saved_path


def main() -> None:
    p = argparse.ArgumentParser(description="Multi-turn image chat (GrsAI Gemini-format)")
    p.add_argument("--base-url", default=os.environ.get("GRS_BASE_URL", "https://grsai.dakka.com.cn"))
    p.add_argument("--model", default=(os.environ.get("GRS_GEMINI_MODEL") or get_default_gemini_format_model()))
    p.add_argument("--size", choices=SIZES, default=os.environ.get("IMAGE_SIZE", "2K"))
    p.add_argument("--aspect", choices=ASPECTS, default=os.environ.get("ASPECT_RATIO", "16:9"))
    p.add_argument("--output-dir", "-o", default=".", help="Directory to auto-save generated images")
    args = p.parse_args()

    api_key = os.environ.get("GRS_API_KEY") or (str(_LOCAL_GRS_API_KEY).strip() if _LOCAL_GRS_API_KEY else None)
    if not api_key:
        print("Error: 未找到 GrsAI API Key（请在 _grs_local_key.py 或 GRS_API_KEY 中配置）", file=sys.stderr)
        sys.exit(1)

    chat = ImageChatGrs(
        base_url=args.base_url,
        api_key=api_key,
        model=args.model,
        image_size=args.size,
        aspect_ratio=args.aspect,
        output_dir=Path(args.output_dir),
    )

    print(f"GrsAI Image Chat (Gemini-format) model={args.model} size={args.size} aspect={args.aspect}")
    print("Commands: /save [name], /load <path_or_url>, /clear, /quit")
    print("-" * 60)

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        if user_input.startswith("/"):
            parts = user_input.split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else None

            if cmd == "/quit":
                print("Goodbye!")
                break
            if cmd == "/clear":
                chat.clear()
                print("Conversation cleared.")
                continue
            if cmd == "/load":
                if not arg:
                    print("Usage: /load <path_or_url>")
                    continue
                try:
                    chat.load_image(arg)
                    print(f"Loaded image: {arg}")
                except Exception as e:
                    print(f"Error loading image: {e}")
                continue
            if cmd == "/save":
                saved = chat.save_image(arg)
                if saved:
                    print(f"Image saved: {saved}")
                else:
                    print("No image to save yet.")
                continue

            print(f"Unknown command: {cmd}")
            continue

        try:
            text, saved_path = chat.send(user_input)
            if text:
                print(f"\nModel: {text}")
            if saved_path:
                print(f"\n[Image generated: {saved_path}]")
        except Exception as e:
            print(f"\nError: {e}")


if __name__ == "__main__":
    main()

