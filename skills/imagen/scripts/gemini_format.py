#!/usr/bin/env python3
"""
GrsAI Gemini-format (streamGenerateContent) helper.

This module implements the Gemini REST "streamGenerateContent" compatible flow against GrsAI:
  POST {BASE_URL}/v1beta/models/{model}:streamGenerateContent

It is intentionally dependency-free (standard library only).
"""

import base64
import json
import mimetypes
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def read_bytes_from_url(url: str, timeout_seconds: int = 60) -> bytes:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
        return resp.read()


def inline_part_for_image_path(path: Path) -> Dict[str, Any]:
    mime = mimetypes.guess_type(str(path))[0] or "image/png"
    data = base64.b64encode(path.read_bytes()).decode("utf-8")
    return {"inlineData": {"mimeType": mime, "data": data}}


def inline_part_for_image_url(url: str) -> Dict[str, Any]:
    # Best-effort: download and embed
    b = read_bytes_from_url(url)
    mime = mimetypes.guess_type(url)[0] or "image/png"
    data = base64.b64encode(b).decode("utf-8")
    return {"inlineData": {"mimeType": mime, "data": data}}


def try_parse_json_stream(raw: bytes) -> List[Dict[str, Any]]:
    """Parse possible JSON / JSON-lines / SSE 'data:' lines."""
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


def extract_text_and_image_b64(objs: List[Dict[str, Any]]) -> Tuple[Optional[str], Optional[str]]:
    text_out: Optional[str] = None
    img_b64: Optional[str] = None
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
            if not isinstance(part, dict):
                continue
            if "text" in part and isinstance(part.get("text"), str):
                text_out = part["text"]
            inline = part.get("inlineData") or part.get("inline_data")
            if isinstance(inline, dict):
                data = inline.get("data")
                if isinstance(data, str) and data:
                    img_b64 = data
    return text_out, img_b64


def post_json(url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout_seconds: int = 180) -> bytes:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
        return resp.read()


def call_stream_generate_content(
    *,
    base_url: str,
    model: str,
    payload: Dict[str, Any],
    api_key: str,
    timeout_seconds: int = 180,
) -> bytes:
    base_url = base_url.rstrip("/")
    url = f"{base_url}/v1beta/models/{model}:streamGenerateContent"

    # 1) Authorization Bearer
    try:
        return post_json(
            url,
            payload,
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            timeout_seconds=timeout_seconds,
        )
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403):
            raise
    except Exception:
        pass

    # 2) x-goog-api-key
    try:
        return post_json(
            url,
            payload,
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            timeout_seconds=timeout_seconds,
        )
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403):
            raise
    except Exception:
        pass

    # 3) ?key=
    return post_json(
        f"{url}?key={api_key}",
        payload,
        headers={"Content-Type": "application/json"},
        timeout_seconds=timeout_seconds,
    )


def get_default_gemini_format_model() -> str:
    return os.environ.get("GRS_GEMINI_MODEL", "nano-banana-pro")

