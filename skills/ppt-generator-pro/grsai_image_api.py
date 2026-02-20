#!/usr/bin/env python3
"""
GrsAI 图片生成 API
使用 Nano Banana Pro 生成 PPT 图片
"""

import os
import sys
import json
import time
import base64
import subprocess
import urllib.request
import urllib.error
from pathlib import Path
from typing import Optional, List, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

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


def _image_to_base64(image_path: str) -> str:
    """将本地图片转换为 Base64 字符串（不带 data: 前缀）"""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def _normalize_urls(urls: Optional[list]) -> Optional[list]:
    """支持 URL 或本地图片路径，统一转换为 API 可接受的列表"""
    if not urls:
        return None

    normalized = []
    for item in urls:
        if isinstance(item, str) and os.path.exists(item):
            normalized.append(_image_to_base64(item))
        else:
            normalized.append(item)
    return normalized


def generate_image(
    prompt: str,
    output_path: str,
    model: str = "nano-banana-pro",
    aspect_ratio: str = "16:9",
    image_size: str = "2K",
    urls: Optional[list] = None,
    max_retries: int = 3,
) -> Optional[str]:
    """
    使用 GrsAI Nano Banana API 生成图片
    
    Args:
        prompt: 提示词
        output_path: 输出图片路径
        model: 模型名称 (nano-banana-fast, nano-banana, nano-banana-pro, etc.)
        aspect_ratio: 输出比例 (1:1, 16:9, 9:16, 4:3, etc.)
        image_size: 图片大小 (1K, 2K, 4K)
        urls: 参考图片 URL 列表（可选）
        max_retries: 最大重试次数
    
    Returns:
        生成的图片路径，失败返回 None
    """
    api_key = get_api_key()
    base_url = get_base_url()
    endpoint = f"{base_url}/v1/draw/nano-banana"
    
    # 构建请求数据
    request_data = {
        "model": model,
        "prompt": prompt,
        "aspectRatio": aspect_ratio,
        "imageSize": image_size,
        "webHook": "-1",  # 轮询模式
        "shutProgress": False,
    }
    
    # 如果有参考图片
    if urls:
        request_data["urls"] = _normalize_urls(urls)
    
    print(f"  调用 GrsAI API...")
    print(f"  模型: {model}")
    print(f"  比例: {aspect_ratio}")
    print(f"  分辨率: {image_size}")
    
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
            return _poll_result(task_id, output_path, max_retries)
            
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8")
        print(f"  ✗ HTTP 错误 {e.code}: {error_body}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"  ✗ 请求失败: {e}", file=sys.stderr)
        return None


def _poll_result(task_id: str, output_path: str, max_retries: int = 3) -> Optional[str]:
    """轮询获取生成结果"""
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
                        time.sleep(2)
                        continue
                    else:
                        print(f"  ✗ 获取结果失败: {result.get('msg', 'Unknown error')}", file=sys.stderr)
                        return None
                
                data = result.get("data", {})
                status = data.get("status")
                progress = data.get("progress", 0)
                
                if status == "running":
                    elapsed = time.time() - start_time
                    print(f"  进度: {progress}% ({elapsed:.1f}s)", end="\r")
                    time.sleep(2)
                    continue
                
                elif status == "succeeded":
                    elapsed = time.time() - start_time
                    print(f"  ✓ 生成成功 ({elapsed:.1f}s)       ")
                    
                    # 获取图片 URL
                    results = data.get("results", [])
                    if not results or len(results) == 0:
                        print(f"  ✗ 未获取到图片结果", file=sys.stderr)
                        return None
                    
                    image_url = results[0].get("url")
                    if not image_url:
                        print(f"  ✗ 未获取到图片 URL", file=sys.stderr)
                        return None
                    
                    # 下载图片
                    print(f"  下载图片...")
                    return _download_image(image_url, output_path)
                
                elif status == "failed":
                    failure_reason = data.get("failure_reason", "unknown")
                    error_msg = data.get("error", "")
                    print(f"  ✗ 生成失败: {failure_reason}", file=sys.stderr)
                    if error_msg:
                        print(f"    详情: {error_msg}", file=sys.stderr)
                    return None
                
                else:
                    print(f"  ⚠️  未知状态: {status}", file=sys.stderr)
                    time.sleep(2)
                    continue
                    
        except Exception as e:
            print(f"  ⚠️  轮询出错: {e}，重试中... ({retry_count + 1}/{max_retries})")
            retry_count += 1
            time.sleep(2)
    
    print(f"  ✗ 达到最大重试次数", file=sys.stderr)
    return None


def _download_image(url: str, output_path: str) -> Optional[str]:
    """下载图片到本地"""
    try:
        # 确保输出目录存在
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)
        
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=30) as response:
            image_data = response.read()
            
        with open(output_path, "wb") as f:
            f.write(image_data)
        
        print(f"  ✓ 图片已保存: {output_path}")
        return output_path
        
    except Exception as e:
        print(f"  ✗ 下载图片失败: {e}", file=sys.stderr)
        return None


def _estimate_complexity_score(prompts: List[str]) -> float:
    """根据提示词长度粗略估计复杂度 (0~1)."""
    if not prompts:
        return 0.3
    avg_len = sum(len(p) for p in prompts) / max(1, len(prompts))
    # 经验阈值：>800 高复杂度，<200 低复杂度
    if avg_len >= 800:
        return 0.85
    if avg_len <= 200:
        return 0.2
    return 0.5


def calculate_optimal_parallel(total_jobs: int, complexity_score: float) -> int:
    """
    智能计算并发数（3~10）。
    参考规则：
    - 页数越多并发越高
    - 内容越复杂并发越低
    """
    if total_jobs <= 10:
        base = 3
    elif total_jobs <= 20:
        base = 5
    elif total_jobs <= 50:
        base = 7
    else:
        base = 10

    if complexity_score > 0.8:
        base = max(3, base - 2)
    elif complexity_score < 0.3:
        base = min(10, base + 2)

    return base


def run_batch_concurrent(
    batch_file: str,
    parallel: Optional[int],
    model: str,
    aspect_ratio: str,
    image_size: str,
    ref_image: Optional[str],
    cleanup: bool,
) -> bool:
    """批量并发生成图片（支持 JSONL 或 output_path<TAB>prompt）"""
    batch_path = Path(batch_file)
    if not batch_path.exists():
        print(f"Error: batch file not found: {batch_path}", file=sys.stderr)
        return False

    jobs: List[Tuple[str, str]] = []  # (prompt, output_path)
    prompts: List[str] = []
    for raw in batch_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        output_path: Optional[str] = None
        prompt: Optional[str] = None

        # 优先尝试 JSONL
        if line.startswith("{"):
            try:
                record = json.loads(line)
                output_path = (record.get("output_path") or record.get("output") or "").strip()
                prompt = (record.get("prompt") or "").strip()
            except Exception:
                output_path = None
                prompt = None

        # 兼容旧格式（TAB 或 |）
        if not output_path or not prompt:
            if "\t" in line:
                left, right = line.split("\t", 1)
                output_path, prompt = left.strip(), right.strip()
            elif "|" in line:
                left, right = line.split("|", 1)
                output_path, prompt = left.strip(), right.strip()

        if not output_path or not prompt:
            continue

        jobs.append((prompt, output_path))
        prompts.append(prompt)

    if not jobs:
        print("Error: batch file contains no valid jobs", file=sys.stderr)
        return False

    if parallel is None:
        complexity_score = _estimate_complexity_score(prompts)
        parallel = calculate_optimal_parallel(len(jobs), complexity_score)
        print(f"🤖 智能并发数: {parallel}（任务数 {len(jobs)}）")
    else:
        print(f"🚀 批量生成：{len(jobs)} 个任务，并发 {parallel}")

    script_path = Path(__file__).resolve()
    base_cmd = [sys.executable, str(script_path)]
    common_flags = [
        "--model", model,
        "--aspect-ratio", aspect_ratio,
        "--size", image_size,
    ]
    if ref_image:
        common_flags += ["--ref-image", ref_image]

    def run_job(job_prompt: str, job_output: str):
        cmd = base_cmd + [job_prompt, job_output] + common_flags
        return job_output, subprocess.run(cmd, capture_output=True, text=True)

    failures: List[Tuple[str, str]] = []
    with ThreadPoolExecutor(max_workers=parallel) as ex:
        futures = [ex.submit(run_job, p, o) for (p, o) in jobs]
        for fut in as_completed(futures):
            out_path, proc = fut.result()
            if proc.returncode == 0:
                print(f"✅ 完成: {out_path}")
            else:
                failures.append((out_path, (proc.stderr or proc.stdout or "").strip()))
                print(f"❌ 失败: {out_path}", file=sys.stderr)

    if failures:
        print(f"\n⚠️  部分任务失败（{len(failures)}/{len(jobs)}）", file=sys.stderr)
        for out_path, err in failures[:5]:
            print(f"- {out_path}: {err[:200]}", file=sys.stderr)
        success = False
    else:
        print("\n✅ 批量任务全部完成")
        success = True

    if cleanup and success:
        try:
            batch_path.unlink(missing_ok=True)
            print(f"🧹 已清理批量任务文件: {batch_path}")
        except Exception as e:
            print(f"Warning: 批量任务文件清理失败: {e}", file=sys.stderr)

    return success


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="GrsAI 图片生成（支持单张与批量并发）"
    )
    parser.add_argument("prompt", nargs="?", help="提示词（单张模式）")
    parser.add_argument("output", nargs="?", help="输出图片路径（单张模式）")
    parser.add_argument("--model", default="nano-banana-pro", help="模型名称")
    parser.add_argument("--aspect-ratio", default="16:9", help="输出比例")
    parser.add_argument("--size", default="2K", help="图片大小")
    parser.add_argument("--ref-image", help="参考图路径或URL（可选）")
    parser.add_argument("--batch-file", help="批量任务文件路径")
    parser.add_argument("--parallel", type=int, help="并发数（不指定则自动判断）")
    parser.add_argument("--cleanup-batch-file", action="store_true", help="完成后删除批量任务文件")

    args = parser.parse_args()

    if args.batch_file:
        ok = run_batch_concurrent(
            batch_file=args.batch_file,
            parallel=args.parallel,
            model=args.model,
            aspect_ratio=args.aspect_ratio,
            image_size=args.size,
            ref_image=args.ref_image,
            cleanup=args.cleanup_batch_file,
        )
        sys.exit(0 if ok else 1)

    if not args.prompt or not args.output:
        parser.print_help()
        print("\nError: 请提供提示词和输出路径，或使用 --batch-file 进行批量生成", file=sys.stderr)
        sys.exit(1)

    urls = [args.ref_image] if args.ref_image else None
    result = generate_image(
        prompt=args.prompt,
        output_path=args.output,
        model=args.model,
        aspect_ratio=args.aspect_ratio,
        image_size=args.size,
        urls=urls,
    )

    if result:
        print(f"\n✅ 成功: {result}")
    else:
        print(f"\n❌ 失败")
        sys.exit(1)
