#!/usr/bin/env python3
"""
VI风格文件生成器
用于根据用户提供的信息自动创建品牌VI风格文件
"""

import os
import sys
from datetime import datetime


def load_template():
    """加载通用模板文件"""
    template_path = os.path.join(os.path.dirname(__file__), 'styles', 'style-template.md')
    with open(template_path, 'r', encoding='utf-8') as f:
        return f.read()


def create_vi_file(brand_name, vi_data, output_path=None):
    """
    创建VI文件
    
    Args:
        brand_name: 品牌名称
        vi_data: VI数据字典，包含：
            - industry: 行业领域
            - target_users: 目标用户
            - core_scenes: 核心场景
            - forbidden_scenes: 禁止场景
            - primary_color: 主色（可选）
            - accent_color: 强调色（可选）
            - visual_style: 视觉风格偏好（可选）
        output_path: 输出路径（可选，默认为styles/custom/）
    
    Returns:
        生成的文件路径
    """
    template = load_template()
    
    # 生成风格ID
    style_id = f"{brand_name.lower().replace(' ', '-')}-vi"
    
    # 替换基础信息
    content = template.replace('[品牌/项目名称]', f'{brand_name} 品牌风格')
    content = content.replace('[风格标识符，如：brand-name-vi]', style_id)
    content = content.replace('[完整的风格名称]', f'{brand_name} 专业PPT风格')
    
    # 替换项目背景
    content = content.replace('[如：农文旅营销培训、企业数字化转型、金融科技、教育培训等]', 
                             vi_data.get('industry', ''))
    content = content.replace('[如：亲子农场主、休闲农场主、企业管理者、开发者等]', 
                             vi_data.get('target_users', ''))
    content = content.replace('[如：乡村、农场、田园、办公、会议、协作等]', 
                             vi_data.get('core_scenes', ''))
    
    # 替换配图原则
    if vi_data.get('core_scenes'):
        scene_examples = f"用户在{vi_data['core_scenes']}中工作的真实场景"
        content = content.replace('（根据项目背景填充具体示例）', f'（如：{scene_examples}）', 1)
    
    if vi_data.get('target_users'):
        user_examples = f"{vi_data['target_users']}的日常工作场景"
        content = content.replace('（根据目标用户填充具体示例）', f'（如：{user_examples}）', 1)
    
    if vi_data.get('core_scenes'):
        core_examples = vi_data['core_scenes']
        content = content.replace('（根据核心场景填充具体示例）', f'（如：{core_examples}）', 1)
    
    if vi_data.get('forbidden_scenes'):
        forbidden_examples = vi_data['forbidden_scenes']
        content = content.replace('（列举具体禁止的场景）', forbidden_examples)
        content = content.replace('[根据项目特点补充其他禁止场景]', f'与{vi_data["industry"]}无关的场景')
    
    # 替换配色方案（如果提供）
    if vi_data.get('primary_color'):
        # 简化处理：在"主色："部分增加用户提供的颜色
        color_section = f"主色：\n- {vi_data['primary_color']} - 用于主标题、标题条背景、重点框线"
        content = content.replace('主色：\n- [主色1代码] - [用途说明]\n- [主色2代码] - [用途说明]', 
                                 color_section)
    
    if vi_data.get('accent_color'):
        color_section = f"强调色：\n- {vi_data['accent_color']} - 用于关键文字高亮、数据标注"
        content = content.replace('强调色：\n- [强调色1代码] - [用途说明]\n- [强调色2代码] - [用途说明]', 
                                 color_section)
    
    # 替换视觉风格描述
    style_desc = {
        '清新专业': '清新专业的扁平化风格，强调内容清晰、去除装饰性元素。',
        '科技感': '现代科技感风格，融合渐变色、玻璃拟态和未来感设计。',
        '温暖可爱': '温暖可爱的矢量插画风格，使用柔和配色和几何化简化。'
    }
    if vi_data.get('visual_style') and vi_data['visual_style'] in style_desc:
        content = content.replace('[一句话概括风格特点，如：清新专业的XXX风格，强调XXX、XXX和XXX]', 
                                 style_desc[vi_data['visual_style']])
    
    # 添加创建时间
    content = content.replace('- v1.0 (YYYY-MM-DD): 初版创建', 
                             f'- v1.0 ({datetime.now().strftime("%Y-%m-%d")}): 通过VI创建器自动生成')
    
    # 确定输出路径
    if output_path is None:
        output_dir = os.path.join(os.path.dirname(__file__), 'styles', 'custom')
        os.makedirs(output_dir, exist_ok=True)
        output_path = os.path.join(output_dir, f'{brand_name}-vi.md')
    
    # 写入文件
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return output_path


def analyze_reference_file(file_path):
    """
    分析参照文件，提取配色和版式信息
    
    Args:
        file_path: 参照文件路径（PPT图片、品牌手册PDF等）
    
    Returns:
        分析结果字典：
        {
            'primary_colors': ['#color1', '#color2'],
            'accent_colors': ['#color3'],
            'layout_features': ['特征1', '特征2'],
            'image_style': '图片风格描述'
        }
    """
    # TODO: 这里可以集成图像分析API
    # 目前返回空结果，由调用者手动填充
    print(f"📊 分析参照文件: {file_path}")
    print("⚠️  注意：自动分析功能待实现，请手动提供配色信息")
    return {
        'primary_colors': [],
        'accent_colors': [],
        'layout_features': [],
        'image_style': ''
    }


def main():
    """命令行入口（用于测试）"""
    if len(sys.argv) < 2:
        print("用法: python create_vi.py <品牌名称>")
        print("示例: python create_vi.py 田园生活学院")
        sys.exit(1)
    
    brand_name = sys.argv[1]
    
    # 示例数据（实际使用时应从用户输入获取）
    vi_data = {
        'industry': '农文旅营销培训',
        'target_users': '亲子农场主、休闲农场主',
        'core_scenes': '乡村、农场、田园、亲子活动',
        'forbidden_scenes': '办公室、会议室、城市商业场景',
        'primary_color': '#2D7A4F',
        'accent_color': '#F4A460',
        'visual_style': '清新专业'
    }
    
    output_path = create_vi_file(brand_name, vi_data)
    print(f"\n✅ VI文件已创建: {output_path}")
    print(f"📝 请检查文件内容，根据需要调整细节")


if __name__ == '__main__':
    main()
