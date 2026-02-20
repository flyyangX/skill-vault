#!/usr/bin/env python3
"""
GrsAI 视频生成 API
支持 Sora2 和 Veo3 模型
"""

import os
import sys
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional, Dict, Any

# Optional local key (personal use)
try:
    from _grs_local_key import GRS_API_KEY as _LOCAL_GRS_API_KEY
    from _grs_local_key import GRS_BASE_URL as _LOCAL_GRS_BASE_URL
except Exception:
    _LOCAL_GRS_API_KEY = None
    _LOCAL_GRS_BASE_URL = None


def get_api_key() -> str:
    """获取 GrsAI API 密钥（优先使用本地配置）"""
    # 1. 优先使用环境变量
    api_key = os.environ.get("GRS_API_KEY")
    
    # 2. 如果环境变量没有，尝试本地配置文件
    if not api_key and isinstance(_LOCAL_GRS_API_KEY, str) and _LOCAL_GRS_API_KEY.strip():
        api_key = _LOCAL_GRS_API_KEY.strip()
    
    # 3. 都没有则报错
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
    """获取 GrsAI 基础 URL（默认国内直连，优先使用本地配置）"""
    # 1. 优先使用环境变量
    base_url = os.environ.get("GRS_BASE_URL")
    
    # 2. 如果环境变量没有，尝试本地配置文件
    if not base_url and isinstance(_LOCAL_GRS_BASE_URL, str) and _LOCAL_GRS_BASE_URL.strip():
        base_url = _LOCAL_GRS_BASE_URL.strip()
    
    # 3. 都没有则使用默认值
    if not base_url:
        base_url = "https://grsai.dakka.com.cn"
    
    return base_url.rstrip("/")


def generate_video_sora2(
    prompt: str,
    output_path: str,
    model: str = "sora-2",
    url: Optional[str] = None,
    aspect_ratio: str = "16:9",
    duration: int = 10,
    size: str = "small",
    max_retries: int = 5,
) -> Optional[str]:
    """
    使用 Sora2 生成视频
    
    Args:
        prompt: 提示词
        output_path: 输出视频路径
        model: 模型名称 (sora-2)
        url: 参考图 URL or Base64（可选）
        aspect_ratio: 输出比例 (9:16, 16:9)
        duration: 视频时长(秒): 10, 15
        size: 视频清晰度 (small, large)
        max_retries: 最大重试次数
    
    Returns:
        生成的视频路径，失败返回 None
    """
    api_key = get_api_key()
    base_url = get_base_url()
    endpoint = f"{base_url}/v1/video/sora-video"
    
    # 构建请求数据
    request_data = {
        "model": model,
        "prompt": prompt,
        "aspectRatio": aspect_ratio,
        "duration": duration,
        "size": size,
        "webHook": "-1",  # 轮询模式
        "shutProgress": False,
    }
    
    # 如果有参考图
    if url:
        request_data["url"] = url
    
    print(f"  调用 Sora2 API...")
    print(f"  模型: {model}")
    print(f"  时长: {duration}秒")
    print(f"  比例: {aspect_ratio}")
    print(f"  清晰度: {size}")
    
    # 发起请求
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(request_data).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            
            if result.get("code") != 0:
                print(f"  ✗ API 请求失败: {result.get('msg', 'Unknown error')}", file=sys.stderr)
                return None
            
            task_id = result.get("data", {}).get("id")
            if not task_id:
                print(f"  ✗ 未获取到任务 ID", file=sys.stderr)
                return None
            
            print(f"  任务 ID: {task_id}")
            print(f"  等待生成...")
            
            # 轮询获取结果
            return _poll_video_result(task_id, output_path, max_retries, "sora2")
            
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8")
        print(f"  ✗ HTTP 错误 {e.code}: {error_body}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"  ✗ 请求失败: {e}", file=sys.stderr)
        return None


def generate_video_veo(
    prompt: str,
    output_path: str,
    model: str = "veo3.1-fast",
    first_frame_url: Optional[str] = None,
    last_frame_url: Optional[str] = None,
    urls: Optional[list] = None,
    aspect_ratio: str = "16:9",
    max_retries: int = 5,
) -> Optional[str]:
    """
    使用 Veo3 生成视频
    
    Args:
        prompt: 提示词
        output_path: 输出视频路径
        model: 模型名称 (veo3.1-fast, veo3.1-pro)
        first_frame_url: 首帧图片 URL（可选）
        last_frame_url: 尾帧图片 URL（可选，需搭配首帧）
        urls: 参考图片 URL 列表（最多3张，不可搭配首尾帧）
        aspect_ratio: 输出比例 (16:9, 9:16)
        max_retries: 最大重试次数
    
    Returns:
        生成的视频路径，失败返回 None
    """
    api_key = get_api_key()
    base_url = get_base_url()
    endpoint = f"{base_url}/v1/video/veo"
    
    # 构建请求数据
    request_data = {
        "model": model,
        "prompt": prompt,
        "aspectRatio": aspect_ratio,
        "webHook": "-1",  # 轮询模式
        "shutProgress": False,
    }
    
    # 首尾帧模式
    if first_frame_url:
        request_data["firstFrameUrl"] = first_frame_url
        if last_frame_url:
            request_data["lastFrameUrl"] = last_frame_url
    # 参考图模式
    elif urls:
        request_data["urls"] = urls[:3]  # 最多3张
    
    print(f"  调用 Veo3 API...")
    print(f"  模型: {model}")
    print(f"  比例: {aspect_ratio}")
    if first_frame_url:
        print(f"  首尾帧模式")
    elif urls:
        print(f"  参考图模式 ({len(urls)} 张)")
    
    # 发起请求
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(request_data).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            
            if result.get("code") != 0:
                print(f"  ✗ API 请求失败: {result.get('msg', 'Unknown error')}", file=sys.stderr)
                return None
            
            task_id = result.get("data", {}).get("id")
            if not task_id:
                print(f"  ✗ 未获取到任务 ID", file=sys.stderr)
                return None
            
            print(f"  任务 ID: {task_id}")
            print(f"  等待生成...")
            
            # 轮询获取结果
            return _poll_video_result(task_id, output_path, max_retries, "veo")
            
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8")
        print(f"  ✗ HTTP 错误 {e.code}: {error_body}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"  ✗ 请求失败: {e}", file=sys.stderr)
        return None


def _poll_video_result(
    task_id: str, output_path: str, max_retries: int, model_type: str
) -> Optional[str]:
    """轮询获取视频生成结果"""
    api_key = get_api_key()
    base_url = get_base_url()
    result_endpoint = f"{base_url}/v1/draw/result"
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    
    request_data = {"id": task_id}
    
    start_time = time.time()
    retry_count = 0
    last_progress = 0
    
    while retry_count < max_retries:
        try:
            req = urllib.request.Request(
                result_endpoint,
                data=json.dumps(request_data).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            
            with urllib.request.urlopen(req, timeout=30) as response:
                result = json.loads(response.read().decode("utf-8"))
                
                if result.get("code") != 0:
                    # 任务不存在或其他错误
                    if result.get("code") == -22:
                        print(f"  ⚠️  任务不存在，重试中... ({retry_count + 1}/{max_retries})")
                        retry_count += 1
                        time.sleep(3)
                        continue
                    else:
                        print(f"  ✗ 获取结果失败: {result.get('msg', 'Unknown error')}", file=sys.stderr)
                        return None
                
                data = result.get("data", {})
                status = data.get("status")
                progress = data.get("progress", 0)
                
                if status == "running":
                    elapsed = time.time() - start_time
                    if progress != last_progress:
                        print(f"  进度: {progress}% ({elapsed:.1f}s)", end="\r")
                        last_progress = progress
                    time.sleep(3)
                    continue
                
                elif status == "succeeded":
                    elapsed = time.time() - start_time
                    print(f"  ✓ 生成成功 ({elapsed:.1f}s)       ")
                    
                    # 获取视频 URL
                    if model_type == "sora2":
                        results = data.get("results", [])
                        if not results or len(results) == 0:
                            print(f"  ✗ 未获取到视频结果", file=sys.stderr)
                            return None
                        video_url = results[0].get("url")
                    else:  # veo
                        video_url = data.get("url")
                    
                    if not video_url:
                        print(f"  ✗ 未获取到视频 URL", file=sys.stderr)
                        return None
                    
                    # 下载视频
                    print(f"  下载视频...")
                    return _download_video(video_url, output_path)
                
                elif status == "failed":
                    failure_reason = data.get("failure_reason", "unknown")
                    error_msg = data.get("error", "")
                    print(f"  ✗ 生成失败: {failure_reason}", file=sys.stderr)
                    if error_msg:
                        print(f"    详情: {error_msg}", file=sys.stderr)
                    return None
                
                else:
                    print(f"  ⚠️  未知状态: {status}", file=sys.stderr)
                    time.sleep(3)
                    continue
                    
        except Exception as e:
            print(f"  ⚠️  轮询出错: {e}，重试中... ({retry_count + 1}/{max_retries})")
            retry_count += 1
            time.sleep(3)
    
    print(f"  ✗ 达到最大重试次数", file=sys.stderr)
    return None


def _download_video(url: str, output_path: str) -> Optional[str]:
    """下载视频到本地"""
    try:
        # 确保输出目录存在
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)
        
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=60) as response:
            video_data = response.read()
            
        with open(output_path, "wb") as f:
            f.write(video_data)
        
        print(f"  ✓ 视频已保存: {output_path}")
        return output_path
        
    except Exception as e:
        print(f"  ✗ 下载视频失败: {e}", file=sys.stderr)
        return None


if __name__ == "__main__":
    # 测试
    import argparse
    
    parser = argparse.ArgumentParser(description="GrsAI 视频生成测试")
    parser.add_argument("prompt", help="提示词")
    parser.add_argument("output", help="输出视频路径")
    parser.add_argument("--model", choices=["sora2", "veo"], default="veo", help="模型类型")
    parser.add_argument("--image", help="参考图片 URL")
    
    args = parser.parse_args()
    
    if args.model == "sora2":
        result = generate_video_sora2(
            prompt=args.prompt,
            output_path=args.output,
            url=args.image,
        )
    else:
        result = generate_video_veo(
            prompt=args.prompt,
            output_path=args.output,
            first_frame_url=args.image,
        )
    
    if result:
        print(f"\n✅ 成功: {result}")
    else:
        print(f"\n❌ 失败")
        sys.exit(1)
