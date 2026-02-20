#!/usr/bin/env python3
"""
视频生成器适配器
统一 Sora2 和 Veo 的接口，兼容原有 Kling API 接口风格
"""

import os
import sys
import base64
from pathlib import Path
from typing import Optional
from grsai_video_api import generate_video_sora2, generate_video_veo


class VideoGeneratorAdapter:
    """视频生成器适配器（统一接口）"""

    def __init__(self, model_type: str = "veo"):
        """
        初始化视频生成器
        
        Args:
            model_type: 视频模型类型 ("sora2" 或 "veo"，默认 "veo")
        """
        self.model_type = model_type
        
        # 检查 API Key
        api_key = os.environ.get("GRS_API_KEY")
        if not api_key:
            raise ValueError(
                f"❌ GRS_API_KEY 未配置！\n"
                f"请在 .env 文件中配置：\n"
                f"  GRS_API_KEY=your-grsai-key"
            )
        
        print(f"✅ 视频生成器初始化成功")
        print(f"   模型类型: {self.model_type.upper()}")
        print(f"   API Key: {api_key[:8]}...{api_key[-4:]}")

    def _image_to_base64(self, image_path: str) -> str:
        """将图片转换为 Base64 编码"""
        with open(image_path, 'rb') as f:
            image_data = f.read()
        return base64.b64encode(image_data).decode('utf-8')

    def _upload_image_get_url(self, image_path: str) -> str:
        """
        上传图片并获取 URL（简化版）
        注意：GrsAI 支持 Base64，这里直接返回 data URI
        """
        base64_data = self._image_to_base64(image_path)
        # 检测图片格式
        ext = Path(image_path).suffix.lower()
        mime_type = "image/png" if ext == ".png" else "image/jpeg"
        return f"data:{mime_type};base64,{base64_data}"

    def generate_and_download(
        self,
        image_start: str,
        image_end: Optional[str] = None,
        prompt: str = "",
        output_path: str = "output.mp4",
        model_name: str = "veo3.1-fast",
        duration: str = "10",
        mode: str = "pro",
    ) -> str:
        """
        生成视频并下载（兼容 Kling API 接口风格）
        
        Args:
            image_start: 起始帧图片路径
            image_end: 结束帧图片路径（可选，用于首尾帧控制）
            prompt: 视频生成提示词
            output_path: 输出视频路径
            model_name: 模型名称（sora-2 或 veo3.1-fast/veo3.1-pro）
            duration: 视频时长（仅 Sora2 使用，10 或 15 秒）
            mode: 生成模式（std/pro，仅用于日志显示）
        
        Returns:
            output_path: 生成的视频文件路径
        """
        print(f"\n🎬 开始生成视频...")
        print(f"   模型: {self.model_type.upper()}")
        print(f"   起始帧: {Path(image_start).name}")
        if image_end:
            print(f"   结束帧: {Path(image_end).name}")
        print(f"   提示词: {prompt[:100]}..." if len(prompt) > 100 else f"   提示词: {prompt}")

        # 转换图片为 URL/Base64
        first_frame_url = self._upload_image_get_url(image_start)
        last_frame_url = None
        if image_end:
            last_frame_url = self._upload_image_get_url(image_end)

        # 根据模型类型调用不同的 API
        if self.model_type == "sora2":
            # Sora2：使用单张参考图
            result = generate_video_sora2(
                prompt=prompt,
                output_path=output_path,
                model="sora-2",
                url=first_frame_url if not image_end else None,  # 如果有结束帧，不用参考图模式
                aspect_ratio="16:9",
                duration=int(duration) if duration in ["10", "15"] else 10,
                size="large" if mode == "pro" else "small",
            )
        else:
            # Veo：支持首尾帧控制
            result = generate_video_veo(
                prompt=prompt,
                output_path=output_path,
                model=model_name if model_name.startswith("veo") else "veo3.1-fast",
                first_frame_url=first_frame_url,
                last_frame_url=last_frame_url if image_end else None,
                aspect_ratio="16:9",
            )

        if not result:
            raise Exception(f"视频生成失败")

        print(f"✅ 视频生成成功: {output_path}")
        return result


if __name__ == "__main__":
    # 测试
    import argparse

    parser = argparse.ArgumentParser(description="视频生成器适配器测试")
    parser.add_argument("prompt", help="提示词")
    parser.add_argument("image_start", help="起始帧图片")
    parser.add_argument("output", help="输出视频路径")
    parser.add_argument("--image-end", help="结束帧图片（可选）")
    parser.add_argument("--model", choices=["sora2", "veo"], default="veo", help="模型类型")

    args = parser.parse_args()

    adapter = VideoGeneratorAdapter(model_type=args.model)
    result = adapter.generate_and_download(
        image_start=args.image_start,
        image_end=args.image_end,
        prompt=args.prompt,
        output_path=args.output,
    )

    print(f"\n✅ 成功: {result}")
