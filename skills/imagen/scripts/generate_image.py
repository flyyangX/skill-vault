#!/usr/bin/env python3
"""
Imagen - Multi-Model Image Generation Script

支持文生图和图生图，通过 GrsAI 中转服务调用
Works on Windows, macOS, and Linux.

Usage:
    # 文生图
    python generate_image.py "prompt" [output_path] [--model MODEL_NAME]
    
    # 图生图
    python generate_image.py "prompt" [output_path] --input-image input.png

Environment variables:
    GRS_API_KEY (required) - Your GrsAI API key
    GRS_BASE_URL (optional) - API base URL (e.g. https://grsai.dakka.com.cn)
    IMAGE_SIZE (optional) - Image size (depends on model)
"""

import argparse
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error
import mimetypes
import uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional, Tuple

# Default request/poll timeout (seconds). Override via env var GRS_TIMEOUT_SECONDS.
try:
    DEFAULT_TIMEOUT_SECONDS = max(60, int(os.environ.get("GRS_TIMEOUT_SECONDS", "600")))
except Exception:
    DEFAULT_TIMEOUT_SECONDS = 600

# Optional local key (personal use)
try:
    from _grs_local_key import GRS_API_KEY as _LOCAL_GRS_API_KEY  # type: ignore
except Exception:
    _LOCAL_GRS_API_KEY = None  # type: ignore

# Gemini-format (streamGenerateContent) helper (local module)
try:
    from gemini_format import (
        call_stream_generate_content,
        extract_text_and_image_b64,
        get_default_gemini_format_model,
        inline_part_for_image_path,
        inline_part_for_image_url,
        try_parse_json_stream,
    )
except Exception:
    # allow running even if module missing; draw-mode still works
    call_stream_generate_content = None  # type: ignore
    extract_text_and_image_b64 = None  # type: ignore
    get_default_gemini_format_model = None  # type: ignore
    inline_part_for_image_path = None  # type: ignore
    inline_part_for_image_url = None  # type: ignore
    try_parse_json_stream = None  # type: ignore

# 支持的模型配置
MODELS = {
    "gpt-image": {
        "id": "gpt-image-1.5",
        "name": "GPT Image 1.5 (GrsAI)",
        "api_type": "grs-draw",
        "endpoint_path": "/v1/draw/completions",
        "sizes": ["auto", "1:1", "2:3", "3:2"],
        "default_size": "1:1",
        "supports_image_input": True,
        "requires_image_input": False,
        # gpt-image 支持的 model 值（API 文档：sora-image 或 gpt-image-1.5）
        "supported_model_ids": ["sora-image", "gpt-image-1.5"],
    },
    "nano-banana": {
        # 默认用 nano-banana-pro-cl；如需 4K，请使用 pro-4k-vip（文档限制）
        "id": "nano-banana-pro-cl",
        "name": "Nano Banana Pro CL (GrsAI)",
        "api_type": "grs-nano-banana",
        "endpoint_path": "/v1/draw/nano-banana",
        # API 文档：imageSize 支持 1K、2K、4K（不再支持 512）
        "sizes": ["1K", "2K", "4K"],
        "default_size": "2K",
        "supports_image_input": True,
        # 按文档：urls 选填，可不传参考图直接生成
        "requires_image_input": False,
        "fallback_ids": ["nano-banana-pro", "nano-banana-pro-vip"],  # 连续两次失败后改用 pro-vip
    },
}

# Nano Banana 输出比例（来自文档）
NANO_BANANA_ASPECT_RATIOS = [
    "auto",
    "1:1",
    "16:9",
    "9:16",
    "4:3",
    "3:4",
    "3:2",
    "2:3",
    "5:4",
    "4:5",
    "21:9",
]

NANO_BANANA_MODEL_IDS = [
    "nano-banana-fast",
    "nano-banana",
    "nano-banana-pro",
    "nano-banana-pro-vt",
    "nano-banana-pro-cl",
    "nano-banana-pro-vip",      # 仅 1K/2K
    "nano-banana-pro-4k-vip",   # 仅 4K
]

NANO_BANANA_SIZE_BY_MODEL = {
    "nano-banana-pro-vip": {"1K", "2K"},
    "nano-banana-pro-4k-vip": {"4K"},
}

DEFAULT_MODEL = "nano-banana"
DEFAULT_IMAGE2IMAGE_MODEL = "nano-banana"

# 全局 URL 缓存:记录最近生成图片的 URL,用于优化图生图
# {绝对路径: URL}
_IMAGE_URL_CACHE: Dict[str, str] = {}


def get_api_key() -> str:
    """Get the API key from environment variable."""
    api_key = os.environ.get("GRS_API_KEY")
    if not api_key and isinstance(_LOCAL_GRS_API_KEY, str) and _LOCAL_GRS_API_KEY.strip():
        api_key = _LOCAL_GRS_API_KEY.strip()
    if not api_key:
        script_dir = Path(__file__).parent
        local_key_file = script_dir / "_grs_local_key.py"
        print("Error: 未找到 GrsAI API Key。", file=sys.stderr)
        print("请在以下任一位置配置：", file=sys.stderr)
        print(f"  1) 本地文件: {local_key_file}", file=sys.stderr)
        print("  2) 环境变量: export GRS_API_KEY='your-grsai-key'", file=sys.stderr)
        sys.exit(1)
    return api_key


def get_base_url() -> str:
    """Get GrsAI base URL (国内直连优先)."""
    base_url = (os.environ.get("GRS_BASE_URL") or "https://grsai.dakka.com.cn").strip()
    return base_url[:-1] if base_url.endswith("/") else base_url


def read_image_file(image_path: Path) -> bytes:
    """读取图片文件"""
    if not image_path.exists():
        print(f"Error: 图片文件不存在: {image_path}", file=sys.stderr)
        sys.exit(1)
    
    try:
        return image_path.read_bytes()
    except Exception as e:
        print(f"Error: 读取图片失败: {e}", file=sys.stderr)
        sys.exit(1)


def prepare_reference_image(image_path: Path) -> bytes:
    """图生图用：直接读取原图，不做压缩或缩放。"""
    return read_image_file(image_path)


def list_models():
    """列出所有支持的模型"""
    print("\n可用的图像生成模型：\n")
    print("文生图模型：")
    for key, config in MODELS.items():
        if not config.get("requires_image_input", config.get("supports_image_input", False)):
            print(f"  {key:15} - {config['name']:25} (支持尺寸: {', '.join(config['sizes'])})")
    
    print("\n图生图模型：")
    for key, config in MODELS.items():
        if config.get("supports_image_input", False):
            print(f"  {key:15} - {config['name']:25} (支持尺寸: {', '.join(config['sizes'])})")
    
    print(f"\n默认模型: {DEFAULT_MODEL} (文生图)")
    print(f"默认图生图模型: {DEFAULT_IMAGE2IMAGE_MODEL}")
    print("\n使用方式:")
    print("  文生图: python generate_image.py '描述' output.png [--model MODEL]")
    print("  图生图: python generate_image.py '描述' output.png --input-image https://example.com/input.png [--model nano-banana]\n")


def validate_size(size: str, model_key: str) -> str:
    """验证并返回图片尺寸"""
    model_config = MODELS[model_key]
    valid_sizes = model_config["sizes"]
    
    if size not in valid_sizes:
        print(f"Warning: 尺寸 '{size}' 不支持，使用默认尺寸 '{model_config['default_size']}'", file=sys.stderr)
        return model_config["default_size"]
    return size


def validate_aspect_ratio(aspect_ratio: str) -> str:
    if aspect_ratio in NANO_BANANA_ASPECT_RATIOS:
        return aspect_ratio
    print(
        f"Warning: 输出比例 '{aspect_ratio}' 不支持，使用默认 'auto'（支持：{', '.join(NANO_BANANA_ASPECT_RATIOS)}）",
        file=sys.stderr,
    )
    return "auto"


def validate_gemini_aspect(aspect: str) -> str:
    # Gemini-format uses same ratio set; allow auto too
    return validate_aspect_ratio(aspect)


def validate_gemini_size(size: str) -> str:
    if size in {"1K", "2K", "4K"}:
        return size
    # keep consistent default
    print(f"Warning: Gemini-format imageSize '{size}' 不支持，使用 2K", file=sys.stderr)
    return "2K"


def build_gemini_request(prompt: str, size: str, model_id: str) -> bytes:
    """构建 Gemini API 请求"""
    request_data = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}]
            }
        ],
        "generationConfig": {
            "responseModalities": ["IMAGE", "TEXT"],
            "imageConfig": {
                "image_size": size
            }
        }
    }
    return json.dumps(request_data).encode("utf-8")


def build_openai_request(prompt: str, size: str, model_id: str, api_type: str) -> bytes:
    """构建 OpenAI API 请求"""
    request_data = {
        "model": model_id,
        "prompt": prompt,
        "size": size,
        "n": 1
    }
    
    # GPT-Image 不支持 response_format 参数，始终返回 base64
    # DALL-E 需要指定 b64_json
    if api_type != "gpt-image":
        request_data["response_format"] = "b64_json"
    
    return json.dumps(request_data).encode("utf-8")


def build_multipart_formdata(fields: dict, files: dict) -> tuple:
    """构建 multipart/form-data 请求体
    
    Args:
        fields: 文本字段，如 {"prompt": "描述文字"}
        files: 文件字段，如 {"image": (filename, file_bytes, mimetype)}
    
    Returns:
        (body_bytes, content_type)
    """
    boundary = f"----WebKitFormBoundary{uuid.uuid4().hex}"
    body = []
    
    # 添加文本字段
    for key, value in fields.items():
        body.append(f"--{boundary}".encode())
        body.append(f'Content-Disposition: form-data; name="{key}"'.encode())
        body.append(b"")
        body.append(str(value).encode())
    
    # 添加文件字段
    for key, (filename, file_bytes, mimetype) in files.items():
        body.append(f"--{boundary}".encode())
        body.append(f'Content-Disposition: form-data; name="{key}"; filename="{filename}"'.encode())
        body.append(f"Content-Type: {mimetype}".encode())
        body.append(b"")
        body.append(file_bytes)
    
    # 结束标记
    body.append(f"--{boundary}--".encode())
    body.append(b"")
    
    body_bytes = b"\r\n".join(body)
    content_type = f"multipart/form-data; boundary={boundary}"
    
    return body_bytes, content_type


def image_to_data_url(image_path: Path, use_raw_b64: bool = False) -> str:
    """将本地图片转为 data URL（data:image/xxx;base64,xxxx）供图生图参考图使用。

    GrsAI nano-banana：根据 GrsAI 文档，urls 参数期望 URL 或裸 base64。
    - use_raw_b64=True: 返回裸 base64 字符串
    - use_raw_b64=False: 返回 data URL 格式（默认，但可能被部分网关拒绝）
    """
    image_bytes = prepare_reference_image(image_path)
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    if use_raw_b64 or os.environ.get("IMAGEN_REF_RAW_B64", "").strip().lower() in ("1", "true", "yes"):
        return b64
    mime = mimetypes.guess_type(str(image_path))[0] or "image/png"
    return f"data:{mime};base64,{b64}"


def normalize_input_urls(input_images: Optional[List[Path]], use_raw_b64: bool = False, url_cache: Optional[Dict[str, str]] = None) -> List[str]:
    """将输入图片参数规范为 urls 列表(图生图参考图)
    
    优化策略:
    1. 如果是 http(s) URL: 直接传 URL(最优)
    2. 如果是本地文件且在 url_cache 中: 使用缓存的 URL
    3. 否则: 使用裸 base64 字符串(fallback)
    
    Args:
        input_images: 输入图片路径列表
        use_raw_b64: 是否使用裸 base64(True) 或 data URL(False)
        url_cache: 最近生成图片的 URL 缓存 {文件路径: URL}
    """
    if not input_images:
        return []

    urls: List[str] = []
    for p in input_images:
        raw = str(p).strip()
        
        # 策略1: 直接是 URL,优先使用
        if raw.startswith("http://") or raw.startswith("https://"):
            urls.append(raw)
            continue

        # 策略2: 本地文件,检查是否有缓存的 URL
        local_path = Path(raw)
        if local_path.exists():
            # 尝试从缓存获取 URL
            if url_cache:
                cached_url = url_cache.get(str(local_path.resolve()))
                if cached_url:
                    print(f"✨ 使用缓存 URL: {local_path.name}", file=sys.stderr)
                    urls.append(cached_url)
                    continue
            
            # 策略3: fallback 到 base64
            urls.append(image_to_data_url(local_path, use_raw_b64=use_raw_b64))
            continue

        print(f"Error: 无法识别输入图片: {raw}", file=sys.stderr)
        print("请输入本地文件路径或可访问的 http(s) URL。", file=sys.stderr)
        sys.exit(1)

    return urls


def grs_headers(api_key: str) -> Dict[str, str]:
    return {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }


def grs_post_json(url: str, api_key: str, payload: Dict[str, Any], timeout_seconds: int = 180) -> Dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=grs_headers(api_key), method="POST")
    with urllib.request.urlopen(req, timeout=timeout_seconds) as response:
        parsed: Dict[str, Any] = json.loads(response.read().decode("utf-8"))
        # 兼容 GrsAI 的 {code,msg,data} 结构：code != 0 也会走 200
        code = parsed.get("code")
        if isinstance(code, int) and code != 0:
            msg = parsed.get("msg") or parsed.get("message") or "unknown error"
            raise ValueError(f"GrsAI error (code={code}): {msg}")
        return parsed


def grs_unwrap(resp: Dict[str, Any]) -> Dict[str, Any]:
    """兼容 {code,msg,data:{...}} 与直接 {...} 两种格式"""
    data = resp.get("data")
    if isinstance(data, dict):
        return data
    return resp


def grs_extract_job_id(resp_raw: Dict[str, Any], data: Dict[str, Any]) -> Optional[str]:
    """从各种可能的返回结构里提取 job id"""
    job_id = data.get("id")
    if isinstance(job_id, str) and job_id:
        return job_id

    d = resp_raw.get("data")
    if isinstance(d, dict):
        job_id2 = d.get("id")
        if isinstance(job_id2, str) and job_id2:
            return job_id2
    if isinstance(d, str) and d:
        return d

    return None


def grs_poll_result(base_url: str, api_key: str, job_id: str, timeout_seconds: int = 180) -> Dict[str, Any]:
    """轮询 /v1/draw/result 获取最终结果"""
    start = time.time()
    while True:
        resp = grs_post_json(f"{base_url}/v1/draw/result", api_key, {"id": job_id}, timeout_seconds=60)
        data = grs_unwrap(resp)

        status = str(data.get("status") or "").lower()
        progress = data.get("progress")
        if status in {"succeeded", "success", "completed"} or progress == 100:
            return data
        if status in {"failed", "error"}:
            failure_reason = data.get("failure_reason") or data.get("failureReason") or ""
            raise ValueError(f"生成失败: {failure_reason}".strip())
        if time.time() - start > timeout_seconds:
            raise TimeoutError("等待生成结果超时")
        time.sleep(1)


def grs_extract_image_url(data: Dict[str, Any]) -> str:
    """从 GrsAI 返回中提取图片 URL"""
    url = data.get("url")
    if isinstance(url, str) and url:
        return url
    results = data.get("results")
    if isinstance(results, list) and results:
        url2 = results[0].get("url")
        if isinstance(url2, str) and url2:
            return url2
    raise ValueError("响应中未找到图片 URL")


def make_request(
    api_key: str,
    model_key: str,
    prompt: str,
    size: str,
    input_images: Optional[List[Path]] = None,
    model_id_override: Optional[str] = None,
    variants: int = 1,
    webhook: Optional[str] = None,
    shut_progress: bool = False,
) -> dict:
    """发起 API 请求（支持文生图和图生图），支持模型 fallback"""
    model_config = MODELS[model_key]
    model_id = model_id_override or model_config["id"]
    api_type = model_config["api_type"]

    # 获取 fallback 模型列表（如果有）
    fallback_ids = model_config.get("fallback_ids", [])
    model_ids_to_try = [model_id] + fallback_ids
    attempts = 0
    max_attempts = len(model_ids_to_try)

    base_url = get_base_url()

    while attempts < max_attempts:
        current_model_id = model_ids_to_try[attempts]
        if attempts > 0:
            print(f"⚠️  主模型失败，尝试 fallback 模型: {current_model_id}", file=sys.stderr)

        try:
            if api_type == "grs-draw":
                # gpt-image API 参数（严格按照 API 文档）
                payload: Dict[str, Any] = {
                    "model": current_model_id,
                    "prompt": prompt,
                    "size": size,
                    "variants": variants,
                }
                if webhook is not None:
                    payload["webHook"] = webhook
                else:
                    payload["webHook"] = "-1"
                if shut_progress:
                    payload["shutProgress"] = True
                urls = normalize_input_urls(input_images, url_cache=_IMAGE_URL_CACHE)
                if urls:
                    payload["urls"] = urls
                    print(f"📎 参考图: {len(urls)} 张", file=sys.stderr)

                resp_raw = grs_post_json(
                    f"{base_url}{model_config['endpoint_path']}",
                    api_key,
                    payload,
                    timeout_seconds=DEFAULT_TIMEOUT_SECONDS,
                )
                data = grs_unwrap(resp_raw)
                job_id = grs_extract_job_id(resp_raw, data)
                
                if webhook and webhook != "-1":
                    print(f"⚠️  回调模式：任务 ID = {job_id}")
                    print(f"   结果将通过回调接口返回: {webhook}")
                    if job_id and not data.get("url") and not data.get("results"):
                        try:
                            data = grs_poll_result(base_url, api_key, job_id, timeout_seconds=DEFAULT_TIMEOUT_SECONDS)
                        except Exception as e:
                            print(f"⚠️  轮询失败: {e}", file=sys.stderr)
                else:
                    if job_id and not data.get("url") and not data.get("results"):
                        data = grs_poll_result(base_url, api_key, job_id, timeout_seconds=DEFAULT_TIMEOUT_SECONDS)

                return data, api_type

            if api_type == "grs-nano-banana":
                # nano-banana 使用裸 base64 格式(推荐,避免 data URL 被部分网关拒绝)
                urls = normalize_input_urls(input_images, use_raw_b64=True, url_cache=_IMAGE_URL_CACHE)
                aspect_ratio = validate_aspect_ratio(os.environ.get("NANO_BANANA_ASPECT_RATIO", "auto"))

                if current_model_id not in NANO_BANANA_MODEL_IDS:
                    print(f"Error: 不支持的 nano-banana model: {current_model_id}", file=sys.stderr)
                    print(f"支持：{', '.join(NANO_BANANA_MODEL_IDS)}", file=sys.stderr)
                    sys.exit(1)

                allowed_sizes = NANO_BANANA_SIZE_BY_MODEL.get(current_model_id)
                if allowed_sizes and size not in allowed_sizes:
                    if current_model_id == "nano-banana-pro-vip" and size == "4K":
                        print("Warning: nano-banana-pro-vip 不支持 4K，自动切换为 nano-banana-pro-4k-vip", file=sys.stderr)
                        current_model_id = "nano-banana-pro-4k-vip"
                    elif current_model_id == "nano-banana-pro-4k-vip" and size in {"1K", "2K"}:
                        print("Warning: nano-banana-pro-4k-vip 只支持 4K，自动将 size 改为 4K", file=sys.stderr)
                        size = "4K"
                    else:
                        print(f"Error: {current_model_id} 不支持 size={size}", file=sys.stderr)
                        sys.exit(1)

                payload = {
                    "model": current_model_id,
                    "prompt": prompt,
                    "aspectRatio": aspect_ratio,
                    "imageSize": size,
                }
                if webhook is not None:
                    payload["webHook"] = webhook
                else:
                    payload["webHook"] = "-1"
                if shut_progress:
                    payload["shutProgress"] = True
                if urls:
                    payload["urls"] = urls
                    print(f"📎 参考图: {len(urls)} 张", file=sys.stderr)

                resp_raw = grs_post_json(
                    f"{base_url}{model_config['endpoint_path']}",
                    api_key,
                    payload,
                    timeout_seconds=DEFAULT_TIMEOUT_SECONDS,
                )
                data = grs_unwrap(resp_raw)
                job_id = grs_extract_job_id(resp_raw, data)
                
                if webhook and webhook != "-1":
                    print(f"⚠️  回调模式：任务 ID = {job_id}")
                    if job_id and not data.get("url") and not data.get("results"):
                        try:
                            data = grs_poll_result(base_url, api_key, job_id, timeout_seconds=DEFAULT_TIMEOUT_SECONDS)
                        except Exception as e:
                            print(f"⚠️  轮询失败: {e}", file=sys.stderr)
                else:
                    if job_id and not data.get("url") and not data.get("results"):
                        data = grs_poll_result(base_url, api_key, job_id, timeout_seconds=DEFAULT_TIMEOUT_SECONDS)

                return data, api_type

            print(f"Error: 未知模型类型: {api_type}", file=sys.stderr)
            sys.exit(1)

        except urllib.error.HTTPError as e:
            error_body = e.read().decode("utf-8") if e.fp else ""
            print(f"Error: API 请求失败 (HTTP {e.code})", file=sys.stderr)
            if error_body:
                print(f"详情: {error_body}", file=sys.stderr)
            attempts += 1
            if attempts < max_attempts:
                print(f"   尝试 fallback 模型...", file=sys.stderr)
                continue
            else:
                sys.exit(1)
        except urllib.error.URLError as e:
            print(f"Error: 连接失败: {e.reason}", file=sys.stderr)
            attempts += 1
            if attempts < max_attempts:
                print(f"   尝试 fallback 模型...", file=sys.stderr)
                continue
            else:
                sys.exit(1)
        except Exception as e:
            print(f"Error: 请求失败: {e}", file=sys.stderr)
            attempts += 1
            if attempts < max_attempts:
                print(f"   尝试 fallback 模型...", file=sys.stderr)
                continue
            else:
                sys.exit(1)

    return {}, "unknown"



def make_request_gemini_format(
    api_key: str,
    prompt: str,
    output_path: Path,
    *,
    model: str,
    base_url: str,
    image_size: str,
    aspect_ratio: str,
    input_images: Optional[List[Path]] = None,
) -> None:
    """Generate/edit via GrsAI Gemini-compatible streamGenerateContent endpoint."""
    if call_stream_generate_content is None:
        print("Error: gemini_format helper not available", file=sys.stderr)
        sys.exit(1)

    parts: List[Dict[str, Any]] = [{"text": prompt}]
    for p in input_images or []:
        raw = str(p).strip()
        if raw.startswith("http://") or raw.startswith("https://"):
            parts.append(inline_part_for_image_url(raw))
        else:
            lp = Path(raw)
            if not lp.exists():
                print(f"Error: 图片文件不存在: {lp}", file=sys.stderr)
                sys.exit(1)
            parts.append(inline_part_for_image_path(lp))

    payload: Dict[str, Any] = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"],
            "imageConfig": {
                "imageSize": image_size,
                "aspectRatio": aspect_ratio,
            },
        },
    }

    raw = call_stream_generate_content(base_url=base_url, model=model, payload=payload, api_key=api_key)
    objs = try_parse_json_stream(raw)
    _text, img_b64 = extract_text_and_image_b64(objs)
    if not img_b64:
        snippet = raw[:1200].decode("utf-8", errors="replace")
        print("Error: 未找到 inline 图片数据（Gemini-format）。响应片段：", file=sys.stderr)
        print(snippet, file=sys.stderr)
        sys.exit(1)

    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(base64.b64decode(img_b64))


def extract_image_data(response, api_type: str, variants: int = 1):
    """从响应中提取图片数据（base64、URL 或二进制）
    
    Args:
        response: API 响应数据
        api_type: API 类型
        variants: 变体数量（用于决定返回单张还是多张）
    
    Returns:
        - 单张图片：二进制数据 (bytes) 或 base64 字符串 (str) 或 "URL:..." 格式的字符串
        - 多张图片：列表，包含多张图片的 URL 或数据
    """
    try:
        if api_type in {"grs-draw", "grs-nano-banana"}:
            # 检查是否有 results 数组（variants > 1 时会返回多张）
            results = response.get("results")
            if isinstance(results, list) and len(results) > 1:
                # 返回多张图片
                urls = []
                for i, result in enumerate(results, 1):
                    url = result.get("url")
                    if isinstance(url, str) and url:
                        urls.append(f"URL:{url}")
                        # 提取并显示 content（nano-banana 特有）
                        content = result.get("content")
                        if isinstance(content, str) and content:
                            print(f"📝 变体 {i} 描述: {content}")
                if urls:
                    return urls
            
            # 单张图片：检查是否有 content 字段（nano-banana 特有）
            if isinstance(results, list) and len(results) == 1:
                content = results[0].get("content")
                if isinstance(content, str) and content:
                    print(f"📝 图片描述: {content}")
            
            # 单张图片或 fallback 到旧逻辑
            url = grs_extract_image_url(response)
            return f"URL:{url}"

        raise ValueError(f"未知响应解析类型: {api_type}")
    
    except (KeyError, IndexError, TypeError) as e:
        print(f"Error: 解析响应失败: {e}", file=sys.stderr)
        print(f"响应内容: {json.dumps(response, indent=2, ensure_ascii=False)}", file=sys.stderr)
        sys.exit(1)


def save_image(image_data, output_path: Path) -> Optional[str]:
    """保存图片数据(支持 base64、URL 和二进制)
    
    Returns:
        如果图片来自 URL,返回该 URL;否则返回 None
    """
    try:
        # 创建输出目录
        output_dir = output_path.parent
        if output_dir and not output_dir.exists():
            output_dir.mkdir(parents=True, exist_ok=True)
        
        # 判断数据类型
        if isinstance(image_data, bytes):
            # 直接保存二进制数据(图生图)
            output_path.write_bytes(image_data)
            return None
        elif isinstance(image_data, str) and image_data.startswith("URL:"):
            # 从 URL 下载图片
            url = image_data[4:]  # 去掉 "URL:" 前缀
            print(f"正在从 URL 下载图片...")
            
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=60) as response:
                image_bytes = response.read()
                output_path.write_bytes(image_bytes)
            return url  # 返回 URL 供缓存使用
        else:
            # 解码 base64 并保存
            image_bytes = base64.b64decode(image_data)
            output_path.write_bytes(image_bytes)
            return None
    except Exception as e:
        print(f"Error: 保存图片失败: {e}", file=sys.stderr)
        sys.exit(1)

        sys.exit(1)


def get_file_size(path: Path) -> str:
    """获取人类可读的文件大小"""
    size = path.stat().st_size
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def main():
    parser = argparse.ArgumentParser(
        description="多模型图像生成工具（GrsAI 中转）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
文生图示例:
  python generate_image.py "一只可爱的猫" output.png
  python generate_image.py "科技感背景" bg.png --model gpt-image
  python generate_image.py "抽象艺术" art.png --model gpt-image --size 1:1

图生图示例:
  python generate_image.py "把这张图改成水彩画风格" output.png --model nano-banana --input-image https://example.com/input.png

其他:
  python generate_image.py --list-models

支持的模型:
  文生图: gpt-image (默认)
  图生图: nano-banana
        """
    )
    
    parser.add_argument(
        "--batch-file",
        type=str,
        help=(
            "批量任务文件（每行一个任务）。支持三种格式：\n"
            "1) output_path<TAB>prompt\n"
            "2) output_path|prompt\n"
            "3) prompt（需配合 --batch-out-dir 自动命名输出）\n"
            "空行与 # 开头行会被忽略。"
        ),
    )
    parser.add_argument(
        "--batch-out-dir",
        type=str,
        help="批量模式：当行内未指定 output_path 时，输出目录（默认：当前目录）",
    )
    parser.add_argument(
        "--batch-prefix",
        type=str,
        default="batch",
        help="批量模式：自动命名文件前缀（默认：batch）",
    )
    parser.add_argument(
        "--parallel",
        type=int,
        default=3,
        help="批量模式：并发数量（默认：3）",
    )
    parser.add_argument(
        "--cleanup-batch-file",
        action="store_true",
        help="批量模式：全部成功后自动删除 --batch-file（避免遗留临时 txt）",
    )

    parser.add_argument("prompt", nargs="?", help="图片描述文字")
    parser.add_argument("output", nargs="?", default="./generated-image.png",
                        help="输出文件路径 (默认: ./generated-image.png)")
    parser.add_argument("--model", "-m", choices=list(MODELS.keys()),
                        help=f"选择模型 (默认: 文生图用 {DEFAULT_MODEL}, 图生图用 {DEFAULT_IMAGE2IMAGE_MODEL})")
    parser.add_argument(
        "--api",
        choices=["draw", "gemini-format"],
        default="draw",
        help="选择调用方式：draw=GrsAI /v1/draw/*（默认）；gemini-format=GrsAI Gemini兼容 /v1beta/models/*:streamGenerateContent",
    )
    parser.add_argument("--size", "-s", help="图片尺寸 (根据模型而定)")
    parser.add_argument("--aspect-ratio", "-r", help="输出比例（nano-banana 支持 auto/1:1/16:9/21:9 等）")
    parser.add_argument(
        "--gemini-model",
        help="仅 --api gemini-format：指定模型名（默认 nano-banana-fast；也可用 nano-banana-pro 等）",
    )
    parser.add_argument(
        "--nano-banana-model",
        help="仅 nano-banana：指定底层 model（如 nano-banana-pro / nano-banana-pro-vt / nano-banana-pro-cl / nano-banana-pro-vip / nano-banana-pro-4k-vip）",
    )
    parser.add_argument(
        "--input-image",
        "-i",
        action="append",
        help="输入图片路径/URL（可重复传多张作为参考图）",
    )
    parser.add_argument(
        "--variants",
        type=int,
        choices=[1, 2],
        default=1,
        help="批量生成变体数量（1 或 2，每增加一张额外消耗 50 积分，仅 gpt-image 支持）",
    )
    parser.add_argument(
        "--webhook",
        type=str,
        help="回调接口 URL（不填则使用轮询模式，填 '-1' 立即返回 id，gpt-image 和 nano-banana 支持）",
    )
    parser.add_argument(
        "--shut-progress",
        action="store_true",
        help="关闭进度回复，直接返回最终结果（建议搭配 webhook 使用，gpt-image 和 nano-banana 支持）",
    )
    parser.add_argument("--list-models", action="store_true", help="列出所有支持的模型")
    parser.add_argument(
        "--poll-result",
        type=str,
        help="查询指定任务 ID 的结果（用于回调模式或手动查询）",
    )
    
    args = parser.parse_args()
    
    # 处理 --poll-result 模式
    if args.poll_result:
        api_key = get_api_key()
        base_url = get_base_url()
        try:
            data = grs_poll_result(base_url, api_key, args.poll_result)
            results = data.get("results", [])
            if results:
                print(f"✅ 找到 {len(results)} 张图片")
                for i, result in enumerate(results, 1):
                    url = result.get("url")
                    width = result.get("width", "?")
                    height = result.get("height", "?")
                    print(f"\n图片 {i}:")
                    print(f"  URL: {url}")
                    print(f"  尺寸: {width} x {height}")
            else:
                url = data.get("url")
                if url:
                    print(f"✅ 图片 URL: {url}")
                else:
                    print("❌ 未找到图片结果")
                    print(f"响应: {json.dumps(data, indent=2, ensure_ascii=False)}")
        except Exception as e:
            print(f"Error: 查询失败: {e}", file=sys.stderr)
            sys.exit(1)
        return
    
    # -------- 批量并发模式（用子进程并发调用本脚本，避免改动单任务错误处理） --------
    if args.batch_file:
        batch_path = Path(args.batch_file)
        if not batch_path.exists():
            print(f"Error: batch file not found: {batch_path}", file=sys.stderr)
            sys.exit(1)

        out_dir = Path(args.batch_out_dir) if args.batch_out_dir else Path(".")
        if not out_dir.exists():
            out_dir.mkdir(parents=True, exist_ok=True)

        jobs: List[Tuple[str, str]] = []  # (prompt, output_path)
        lines = batch_path.read_text(encoding="utf-8").splitlines()
        auto_idx = 1
        for raw in lines:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue

            output_path: Optional[str] = None
            prompt: Optional[str] = None

            if "\t" in line:
                left, right = line.split("\t", 1)
                output_path, prompt = left.strip(), right.strip()
            elif "|" in line:
                left, right = line.split("|", 1)
                output_path, prompt = left.strip(), right.strip()
            else:
                prompt = line

            if not prompt:
                continue

            if not output_path:
                output_path = str(out_dir / f"{args.batch_prefix}-{auto_idx:02d}.png")
                auto_idx += 1

            jobs.append((prompt, output_path))

        if not jobs:
            print("Error: batch file contains no jobs", file=sys.stderr)
            sys.exit(1)

        # 组装“单任务”子进程命令（不携带 batch 参数，避免递归）
        base_cmd: List[str] = [sys.executable, str(Path(__file__).resolve())]
        common_flags: List[str] = []
        if args.model:
            common_flags += ["--model", args.model]
        if args.size:
            common_flags += ["--size", args.size]
        if args.aspect_ratio:
            common_flags += ["--aspect-ratio", args.aspect_ratio]
        if args.nano_banana_model:
            common_flags += ["--nano-banana-model", args.nano_banana_model]
        if args.input_image:
            for x in args.input_image:
                common_flags += ["--input-image", x]
        if args.variants and args.variants > 1:
            common_flags += ["--variants", str(args.variants)]
        if args.webhook:
            common_flags += ["--webhook", args.webhook]
        if args.shut_progress:
            common_flags += ["--shut-progress"]

        def run_job(job_prompt: str, job_output: str):
            cmd = base_cmd + [job_prompt, job_output] + common_flags
            # 保持环境变量透传（GRS_API_KEY / GRS_BASE_URL 等）
            return job_output, subprocess.run(cmd, capture_output=True, text=True)

        max_workers = max(1, int(args.parallel or 1))
        print(f"🚀 批量生成：{len(jobs)} 个任务，并发 {max_workers}")

        failures: List[Tuple[str, str]] = []
        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            futures = [ex.submit(run_job, p, o) for (p, o) in jobs]
            for fut in as_completed(futures):
                out_path, proc = fut.result()
                if proc.returncode == 0:
                    print(f"✅ 完成: {out_path}")
                else:
                    failures.append((out_path, (proc.stderr or proc.stdout or "").strip()))
                    print(f"❌ 失败: {out_path}", file=sys.stderr)

        if failures:
            print("\n部分任务失败（仅展示前 5 条）：", file=sys.stderr)
            for out_path, err in failures[:5]:
                print(f"- {out_path}: {err[:300]}", file=sys.stderr)
            sys.exit(1)

        print("✅ 批量任务全部完成")

        if args.cleanup_batch_file:
            try:
                batch_path.unlink(missing_ok=True)
                print(f"🧹 已清理批量任务文件: {batch_path}")
            except Exception as e:
                print(f"Warning: 批量任务文件清理失败: {e}", file=sys.stderr)
        return

    # 列出模型
    if args.list_models:
        list_models()
        return
    
    # 检查必需参数
    if not args.prompt:
        parser.print_help()
        print("\nError: 请提供图片描述", file=sys.stderr)
        sys.exit(1)
    
    # 获取配置
    api_key = get_api_key()
    input_images = [Path(x) for x in args.input_image] if args.input_image else None
    
    # 判断模式：图生图 or 文生图
    is_image2image = bool(input_images)
    
    # 自动选择模型
    if args.model:
        model_key = args.model
    else:
        # 如果没有指定模型，根据模式自动选择
        model_key = DEFAULT_IMAGE2IMAGE_MODEL if is_image2image else DEFAULT_MODEL
    
    model_config = MODELS[model_key]
    
    # 验证高级参数是否仅用于 gpt-image
    if args.variants and args.variants > 1 and model_config["api_type"] != "grs-draw":
        print(f"Warning: --variants 参数仅 gpt-image 模型支持，当前模型 '{model_key}' 将忽略此参数", file=sys.stderr)
    
    # 验证模型是否支持当前模式
    supports_image_input = model_config.get("supports_image_input", False)
    requires_image_input = model_config.get("requires_image_input", supports_image_input)
    if is_image2image and not supports_image_input:
        print(f"Error: 模型 '{model_key}' 不支持图生图", file=sys.stderr)
        print(f"请使用支持图生图的模型，如: nano-banana", file=sys.stderr)
        sys.exit(1)
    
    if not is_image2image and requires_image_input:
        print(f"Error: 模型 '{model_key}' 需要提供输入图片", file=sys.stderr)
        print(f"请添加 --input-image 参数或使用文生图模型", file=sys.stderr)
        sys.exit(1)
    
    # 验证尺寸
    size = args.size or os.environ.get("IMAGE_SIZE") or model_config["default_size"]
    size = validate_size(size, model_key)

    aspect_ratio = validate_aspect_ratio(args.aspect_ratio or "auto")
    
    output_path = Path(args.output)
    
    # 显示信息
    mode_text = "图生图" if is_image2image else "文生图"
    print(f"📷 生成图片中... ({mode_text})")
    if is_image2image:
        print(f"输入图片: {', '.join(str(p) for p in (input_images or []))}")
    print(f"提示词: {args.prompt}")
    print(f"模型: {model_config['name']} ({model_config['id']})")
    print(f"尺寸: {size}")
    print(f"输出: {output_path}")
    print()
    
    # 发起请求
    if args.api == "gemini-format":
        gemini_model = (args.gemini_model or (get_default_gemini_format_model() if get_default_gemini_format_model else "nano-banana-pro")).strip()
        # Gemini-format 的 imageSize 默认统一为 2K（除非明确指定 --size 或 IMAGE_SIZE）
        gemini_size = validate_gemini_size(args.size or os.environ.get("IMAGE_SIZE") or "2K")
        gemini_aspect = validate_gemini_aspect(args.aspect_ratio or "16:9")
        make_request_gemini_format(
            api_key,
            args.prompt,
            output_path,
            model=gemini_model,
            base_url=get_base_url(),
            image_size=gemini_size,
            aspect_ratio=gemini_aspect,
            input_images=input_images,
        )
    else:
        # nano-banana 的比例需要额外参数，其他模型忽略
        model_id_override: Optional[str] = None
        if model_config["api_type"] == "grs-nano-banana":
            os.environ["NANO_BANANA_ASPECT_RATIO"] = aspect_ratio
            if args.nano_banana_model:
                model_id_override = args.nano_banana_model.strip()

        # variants 仅 gpt-image 支持，webhook 和 shut_progress 支持 gpt-image 和 nano-banana
        variants = args.variants if model_config["api_type"] == "grs-draw" else 1
        # webhook 和 shut_progress 支持 gpt-image (grs-draw) 和 nano-banana (grs-nano-banana)
        webhook = args.webhook if model_config["api_type"] in {"grs-draw", "grs-nano-banana"} else None
        shut_progress = args.shut_progress if model_config["api_type"] in {"grs-draw", "grs-nano-banana"} else False
        
        response, api_type = make_request(
            api_key, 
            model_key, 
            args.prompt, 
            size, 
            input_images, 
            model_id_override=model_id_override,
            variants=variants,
            webhook=webhook,
            shut_progress=shut_progress,
        )
        
        # 提取并保存图片
        image_data = extract_image_data(response, api_type, variants=args.variants)
        if not image_data:
            print("Error: 未收到图片数据", file=sys.stderr)
            sys.exit(1)
        
        # 处理多张图片（variants > 1）
        if isinstance(image_data, list):
            # 多张图片：根据输出路径生成多个文件名
            base_path = output_path
            stem = base_path.stem
            suffix = base_path.suffix
            parent = base_path.parent
            
            for i, img_data in enumerate(image_data, 1):
                variant_path = parent / f"{stem}-variant{i}{suffix}"
                save_image(img_data, variant_path)
                if variant_path.exists() and variant_path.stat().st_size > 0:
                    file_size = get_file_size(variant_path)
                    print(f"✅ 变体 {i} 已保存: {variant_path} ({file_size})")
            
            # 也保存第一张到原始路径（兼容性）
            save_image(image_data[0], output_path)
            print("✅ 成功！所有变体已保存")
        else:
            # 单张图片
            source_url = save_image(image_data, output_path)
            # 缓存 URL 供后续图生图使用
            if source_url:
                _IMAGE_URL_CACHE[str(output_path.resolve())] = source_url
                print(f"💾 已缓存 URL: {output_path.name}", file=sys.stderr)
            # 验证并报告
            if output_path.exists() and output_path.stat().st_size > 0:
                file_size = get_file_size(output_path)
                print("✅ 成功！图片已保存")
                print(f"文件: {output_path}")
                print(f"大小: {file_size}")
            else:
                print(f"Error: 保存图片失败: {output_path}", file=sys.stderr)
                sys.exit(1)


if __name__ == "__main__":
    main()
