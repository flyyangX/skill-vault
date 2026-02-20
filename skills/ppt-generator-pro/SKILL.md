---
name: ppt-generator-pro
description: 将文档转换为PPT图片。支持Markdown/TXT/DOCX/PDF，多种风格可选，批量生成16:9高质量图片（2K/4K）。当用户需要从文档生成PPT、制作演示文稿时使用。
---

# PPT Generator Pro

将文档转换为精美PPT图片的工具。

## 何时使用

- "把这份文档转成 PPT"
- "生成一个关于 XX 的演示文稿"
- "用这个 Markdown 做一套幻灯片"
- "生成培训课件/产品介绍/汇报材料"

## 快速开始

### 3 步上手

**第 1 步：提供文档**
支持 `.md`、`.txt`、`.docx`、`.pdf`

**第 2 步：选择风格**
系统展示可用风格供选择（见 `styles/` 目录）

**第 3 步：生成**
1. AI 分析文档，建议页数
2. 用户确认/调整
3. 批量生成图片

### 输出格式

- 比例：16:9
- 格式：PNG
- 分辨率：2K (2752x1536) 或 4K (5504x3072)
- 命名：`slide_01.png`, `slide_02.png`, ...

## 核心流程

```
文档 → AI分析 → pages_structure.json → generate_prompts.py → all_prompts.json → batch_generate_direct.py → PNG图片
```

### 步骤0：创建输出文件夹（必须！）

**在源文档目录下创建输出文件夹**，所有生成的文件都放在这里：

```bash
# 示例：源文档 Week3-爆款拆解与SOP提炼/04-Week3课程PPT.md
mkdir -p "Week3-爆款拆解与SOP提炼/Week3-PPT-输出"
```

**输出文件夹命名规则**：`{项目名}-PPT-输出` 或 `{主题}-PPT`

### 步骤1：创建页面结构

AI 分析文档后，在**输出文件夹内**生成 `pages_structure.json`。

**分批生成策略**（内容多时）：
- 页数 ≤ 15 页：一次性生成全部
- 页数 > 15 页：分批生成（每批 8-10 页）
  - 第1批：封面 + Part 1（页1-10）
  - 第2批：Part 2（页11-20）
  - 第3批：Part 3 + 总结（页21-30）
  - 合并到同一个 JSON 文件

```json
[
  {"page_num": 1, "type": "cover", "title": "主标题", "content": "副标题和课程目标..."},
  {"page_num": 2, "type": "chapter", "title": "Part 1：xxx", "content": "章节说明..."},
  {"page_num": 3, "type": "process", "title": "流程", "content": "Step 1：...\nStep 2：..."}
]
```

### 步骤2：生成标准化提示词

```bash
python3 scripts/generate_prompts.py pages_structure.json styles/风格文件.md 2K > all_prompts.json
```

### 步骤3：批量生成图片

**输出位置**：在源文档所在目录下创建输出文件夹

```bash
# 示例：源文档在 /path/to/Week2-课程/04-Week2课程PPT.md
# 输出文件夹：/path/to/Week2-课程/Week2-PPT-输出/

# 先生成 demo（前3页）
python3 scripts/batch_generate_direct.py all_prompts.json /path/to/Week2-课程/Week2-PPT-输出 --start-page 1 --end-page 3

# 确认后生成全部
python3 scripts/batch_generate_direct.py all_prompts.json /path/to/Week2-课程/Week2-PPT-输出
```

## JSON 格式规范

### 必需字段

| 字段 | 类型 | 说明 |
|-----|------|-----|
| `page_num` | number | 页码（从1开始） |
| `type` | string | 页面类型 |
| `title` | string | 页面标题 |
| `content` | string | 页面内容（**推荐字符串格式**） |

### 页面类型

| type | 说明 |
|------|-----|
| `cover` | 封面页 |
| `chapter` | 章节分隔页 |
| `content` | 内容页（默认） |
| `process` | 流程页 |
| `case` | 案例页 |
| `compare` | 对比页 |
| `data` | 数据页 |
| `summary` | 总结页 |

### content 字段格式

**推荐：字符串格式**（保留换行和结构）

```json
{
  "page_num": 3,
  "type": "process",
  "title": "诊断流程",
  "content": "Step 1：展示基本数据（30秒）\n发布内容数、总播放、总点赞\n\nStep 2：展示最好的作品（1.5分钟）\n为什么好？亲子场景吸引力"
}
```

### JSON 生成规范（避免语法错误）

**必须遵守**：

| 规则 | 错误示例 | 正确示例 |
|-----|---------|---------|
| 中文引号用【】 | `"content": "说"你好""` | `"content": "说【你好】"` |
| 换行用 `\n` | 直接换行 | `"第一行\n第二行"` |
| 最后元素无逗号 | `}, ]` | `} ]` |

**验证命令**：
```bash
python3 -c "import json; json.load(open('pages_structure.json')); print('✅ OK')"
```

## 风格系统

风格文件位于 `styles/` 目录：

| 风格 | 文件 | 适用场景 |
|-----|------|---------|
| 渐变毛玻璃 | `gradient-glass.md` | 科技、商务 |
| 矢量插画 | `vector-illustration.md` | 教育、创意 |
| 吉卜力手绘 | `ghibli-style.md` | 温馨、文艺 |
| 青甜乡创VI | `青甜-乡创学院-vi.md` | 农文旅培训 |

**风格选择交互**：
```
发现 4 个可用风格：
1. 渐变毛玻璃 - 科技、商务
2. 矢量插画 - 教育、创意
3. 吉卜力手绘 - 温馨、文艺
4. 青甜乡创VI - 农文旅培训

请选择（输入序号），或描述你想要的风格，我来创建新风格。
```

**创建新风格**：复制 `styles/style-template.md`，参考 [`styles/README.md`](styles/README.md)

## 脚本说明

### generate_prompts.py

将页面结构 + 风格模板 → 标准化提示词

```bash
python3 scripts/generate_prompts.py <pages.json> <style.md> [2K|4K]
```

输出：包含完整风格指导的提示词（约1500-2000字符/页）

### batch_generate_direct.py

调用 imagen skill 批量生成图片

```bash
python3 scripts/batch_generate_direct.py <prompts.json> <output_dir> [options]

选项：
  --resolution 2K|4K    分辨率（默认2K）
  --parallel N          并发数（默认3）
  --start-page N        起始页码
  --end-page N          结束页码
```

**工作原理**：
1. 读取 `all_prompts.json`
2. 生成 `batch_prompts_full.txt`（格式：`输出路径\t提示词`）
3. 调用 imagen skill 的 `--batch-file` 模式批量生成
4. 完成后自动删除中间文件（`--cleanup-batch-file`）

**如果 `batch_prompts_full.txt` 还存在**：说明生成过程被中断，可以直接重新运行脚本。

## 最佳实践

1. **先生成 demo**：生成前 2-3 页确认效果，再批量生成
2. **合理页数**：简短演讲 5-8 页，标准演示 10-15 页
3. **content 用字符串**：避免列表格式导致内容被错误处理
4. **风格一致**：一套 PPT 只用一个风格
5. **输出位置**：在源文档目录下创建输出文件夹，便于管理
6. **分批生成**：超过 15 页时，分批生成 pages_structure.json，避免上下文溢出

## 技术约束

- **依赖**：imagen skill（必需）、docx/pdf skill（可选）
- **模型**：nano-banana-pro
- **生成时间**：2K 约 30-60 秒/页，4K 约 60-90 秒/页

## 参考文档

- [`references/workflow.md`](references/workflow.md) - 详细工作流程
- [`references/troubleshooting.md`](references/troubleshooting.md) - 常见问题修复
- [`references/faq.md`](references/faq.md) - FAQ
- [`styles/README.md`](styles/README.md) - 风格系统指南

---

v2.3 | 2026-01-16
