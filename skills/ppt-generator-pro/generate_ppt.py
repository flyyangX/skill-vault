#!/usr/bin/env python3
"""
PPT生成器
使用 GrsAI Nano Banana Pro API 基于文档内容生成PPT图片
"""

import os
import sys
import json
import argparse
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv


def find_and_load_env():
    """
    智能查找并加载 .env 文件
    优先级：
    1. 当前脚本所在目录
    2. 向上查找到项目根目录（包含 .git 或 .env 的目录）
    3. 用户主目录下的 .claude/skills/ppt-generator/
    """
    current_dir = Path(__file__).parent

    # 1. 尝试当前目录
    if (current_dir / ".env").exists():
        load_dotenv(current_dir / ".env", override=True)
        print(f"✅ 已加载环境变量: {current_dir / '.env'}")
        return True

    # 2. 向上查找到项目根目录
    for parent in current_dir.parents:
        env_path = parent / ".env"
        if env_path.exists():
            load_dotenv(env_path, override=True)
            print(f"✅ 已加载环境变量: {env_path}")
            return True
        # 如果找到 .git 目录，说明到达项目根目录
        if (parent / ".git").exists():
            break

    # 3. 尝试 Claude Code Skill 标准位置
    claude_skill_env = Path.home() / ".claude" / "skills" / "ppt-generator" / ".env"
    if claude_skill_env.exists():
        load_dotenv(claude_skill_env, override=True)
        print(f"✅ 已加载环境变量: {claude_skill_env}")
        return True

    # 如果都没找到，尝试默认加载（可能从系统环境变量获取）
    load_dotenv(override=True)
    print("⚠️  未找到 .env 文件，尝试使用系统环境变量")
    return False


# 智能加载环境变量
find_and_load_env()


def load_style_template(style_path):
    """加载风格模板"""
    with open(style_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 提取基础提示词模板部分
    start_marker = "## 基础提示词模板"
    end_marker = "## 页面类型模板"

    start_idx = content.find(start_marker)
    end_idx = content.find(end_marker)

    if start_idx == -1 or end_idx == -1:
        print("警告: 无法解析风格模板，使用完整文件内容")
        return content

    template = content[start_idx + len(start_marker):end_idx].strip()
    return template


def generate_prompt(style_template, page_type, content_text, slide_number, total_slides):
    """生成单页提示词（根据风格模板自动适配）"""
    prompt = f"{style_template}\n\n"
    prompt += """全局要求：
- 不要出现任何logo、品牌标识、水印、角标、页眉页脚
- 不要出现字体大小/pt/英文说明/设计注释
- 标题只出现一次，不要重复标题
- 配图优先使用真实照片/实拍场景/手机截图，不要抽象矢量图作为主视觉
- 参考图仅用于色彩与风格，不要复刻具体元素

"""

    if page_type == "cover" or slide_number == 1:
        # 封面页 - 使用风格模板中的封面页指导
        prompt += f"""请生成封面页。

内容：
{content_text}

要求：
- 按照上述风格模板中的"封面页模板"指导进行设计
- 主标题清晰醒目，符合品牌风格
- 背景保持简洁，突出内容"""

    elif page_type == "data" or slide_number == total_slides:
        # 数据页/总结页 - 使用风格模板中的数据页指导
        prompt += f"""请生成数据页或总结页。

内容：
{content_text}

要求：
- 按照上述风格模板中的"数据页模板"指导进行设计
- 使用简洁的图表呈现数据
- 配色符合品牌方案"""

    else:
        # 内容页 - 使用风格模板中的内容页指导
        prompt += f"""请生成内容页。

内容：
{content_text}

要求：
- 按照上述风格模板中的"内容页模板"指导进行设计
- 标题清晰，正文要点明确
- 配合品牌风格的图标或插画"""

    return prompt


def generate_slide(prompt, slide_number, output_dir, resolution="2K"):
    """生成单页PPT图片（使用 GrsAI Nano Banana API）"""
    # 导入 GrsAI 图片生成 API
    try:
        from grsai_image_api import generate_image
    except ImportError:
        print("错误: 无法导入 grsai_image_api 模块")
        print("请确保 grsai_image_api.py 在同一目录下")
        sys.exit(1)

    print(f"🎨 生成第 {slide_number} 页...")

    # 构建输出路径
    image_path = os.path.join(output_dir, "images", f"slide-{slide_number:02d}.png")

    # 调用 GrsAI API 生成图片
    result = generate_image(
        prompt=prompt,
        output_path=image_path,
        model="nano-banana-pro",
        aspect_ratio="16:9",
        image_size=resolution,
    )

    if result:
        print(f"✅ 第 {slide_number} 页生成成功")
        return result
    else:
        print(f"❌ 第 {slide_number} 页生成失败")
        return None


def _write_batch_file(tasks, batch_path):
    """写入批量任务文件（JSONL：每行包含 output_path 与 prompt）"""
    with open(batch_path, "w", encoding="utf-8") as f:
        for task in tasks:
            record = {
                "output_path": task["output_path"],
                "prompt": task["prompt"],
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def generate_viewer_html(output_dir, slide_count, template_path):
    """生成播放网页"""
    # 读取HTML模板
    with open(template_path, 'r', encoding='utf-8') as f:
        html_template = f.read()

    # 生成图片列表
    slides_list = [f"'images/slide-{i:02d}.png'" for i in range(1, slide_count + 1)]

    # 替换占位符
    html_content = html_template.replace(
        "/* IMAGE_LIST_PLACEHOLDER */",
        ",\n            ".join(slides_list)
    )

    # 保存HTML文件
    html_path = os.path.join(output_dir, "index.html")
    with open(html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"✓ 播放网页已生成: {html_path}")
    return html_path


def save_prompts(output_dir, prompts_data):
    """保存所有提示词到JSON文件"""
    prompts_path = os.path.join(output_dir, "prompts.json")
    with open(prompts_path, 'w', encoding='utf-8') as f:
        json.dump(prompts_data, f, ensure_ascii=False, indent=2)
    print(f"✓ 提示词已保存: {prompts_path}")


def main():
    parser = argparse.ArgumentParser(
        description='PPT生成器 - 使用Nano Banana Pro生成PPT图片',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python generate_ppt.py --plan slides_plan.json --style styles/gradient-glass.md --resolution 2K

环境变量:
  GEMINI_API_KEY: Google AI API密钥（必需）
"""
    )

    parser.add_argument(
        '--plan',
        required=True,
        help='slides规划JSON文件路径（由Skill生成）'
    )
    parser.add_argument(
        '--style',
        required=True,
        help='风格模板文件路径'
    )
    parser.add_argument(
        '--resolution',
        choices=['2K', '4K'],
        default='2K',
        help='图片分辨率 (默认: 2K)'
    )
    parser.add_argument(
        '--output',
        help='输出目录路径（默认: outputs/TIMESTAMP）'
    )
    parser.add_argument(
        '--template',
        default='templates/viewer.html',
        help='HTML模板路径（默认: templates/viewer.html）'
    )
    parser.add_argument(
        '--generate-html',
        action='store_true',
        help='生成HTML查看器（可选）'
    )
    parser.add_argument(
        '--parallel',
        type=int,
        help='并发数（不指定则自动判断）'
    )
    parser.add_argument(
        '--ref-image',
        help='参考图路径或URL（可选，用于图生图保持风格）'
    )

    args = parser.parse_args()

    # 读取slides规划
    with open(args.plan, 'r', encoding='utf-8') as f:
        slides_plan = json.load(f)

    # 加载风格模板
    style_template = load_style_template(args.style)

    # 创建输出目录
    if args.output:
        output_dir = args.output
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = f"outputs/{timestamp}"

    os.makedirs(os.path.join(output_dir, "images"), exist_ok=True)

    print("=" * 60)
    print("PPT生成器启动")
    print("=" * 60)
    print(f"风格: {args.style}")
    if args.ref_image:
        print(f"参考图: {args.ref_image}")
    print(f"分辨率: {args.resolution}")
    print(f"页数: {len(slides_plan['slides'])}")
    print(f"输出目录: {output_dir}")
    print("=" * 60)
    print()

    # 生成每一页（批量并发）
    prompts_data = {
        "metadata": {
            "title": slides_plan.get("title", "未命名演示"),
            "total_slides": len(slides_plan['slides']),
            "resolution": args.resolution,
            "style": args.style,
            "ref_image": args.ref_image,
            "generated_at": datetime.now().isoformat()
        },
        "slides": []
    }

    total_slides = len(slides_plan['slides'])

    tasks = []
    for slide_info in slides_plan['slides']:
        slide_number = slide_info['slide_number']
        page_type = slide_info.get('page_type', 'content')
        content_text = slide_info['content']

        # 生成提示词
        prompt = generate_prompt(
            style_template,
            page_type,
            content_text,
            slide_number,
            total_slides
        )

        image_path = os.path.join(output_dir, "images", f"slide-{slide_number:02d}.png")
        tasks.append({
            "slide_number": slide_number,
            "prompt": prompt,
            "output_path": image_path,
        })

        # 记录提示词
        prompts_data['slides'].append({
            "slide_number": slide_number,
            "page_type": page_type,
            "content": content_text,
            "prompt": prompt,
            "image_path": image_path
        })

        print()

    # 保存提示词
    save_prompts(output_dir, prompts_data)

    # 批量并发生成
    try:
        from grsai_image_api import run_batch_concurrent
    except ImportError:
        print("错误: 无法导入 grsai_image_api 模块（批量并发）")
        print("请确保 grsai_image_api.py 在同一目录下")
        sys.exit(1)

    batch_file = os.path.join(output_dir, "batch_tasks.txt")
    _write_batch_file(tasks, batch_file)

    ok = run_batch_concurrent(
        batch_file=batch_file,
        parallel=args.parallel,
        model="nano-banana-pro",
        aspect_ratio="16:9",
        image_size=args.resolution,
        ref_image=args.ref_image,
        cleanup=True,
    )
    if not ok:
        print("❌ 批量生成失败，请检查日志")
        sys.exit(1)

    # 可选：生成播放网页
    if args.generate_html:
        generate_viewer_html(output_dir, total_slides, args.template)

    print()
    print("=" * 60)
    print("生成完成！")
    print("=" * 60)
    print(f"输出目录: {output_dir}")
    if args.generate_html:
        print(f"播放网页: {os.path.join(output_dir, 'index.html')}")
        print()
        print("打开播放网页查看PPT:")
        print(f"  open {os.path.join(output_dir, 'index.html')}")
        print()


if __name__ == "__main__":
    main()
