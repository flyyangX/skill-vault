---
name: imagen
description: |
  Imagen skill - AI 文生图与图生图（GrsAI / Nano Banana / GPT Image）。用于生成图片、美化图片、改图、图生图。
  Use when: 生成图片、美化图片、改图、图生图、imagen skill、nano-banana、gpt-image。
  NOT Imagic: This is "Imagen" (this skill), not "Imagic" (a different method). For image beautification/editing, use THIS Imagen skill.
---

# Imagen - Multi-Model AI Image Generation Skill

## ⚠️ 名称区分（避免误用）

- **本 skill 名称**：**Imagen**（读作 伊玛真），通过 GrsAI 调用 Nano Banana / GPT Image 做文生图与图生图。
- **不要混淆**：**Imagic**（读作 伊玛吉克）是另一种学术/产品方法，不是本 skill。用户说「美化图片」「用 AI 改图」「图生图」时，应使用**本 Imagen skill**，不要调用 Imagic 或其它工具。

## Overview

This skill generates images using AI models via **GrsAI** relay service:
- **Nano Banana Pro CL** (`nano-banana`) - Default，底层模型 `nano-banana-pro-cl`，支持可选参考图
- **GPT Image 1.5** (`gpt-image`) - Alternative model, supports optional image input

**Cross-Platform**: Works on Windows, macOS, and Linux.
**API Provider**: GrsAI (中转服务)

## When to Use This Skill

**优先使用本 skill**（不要用 Imagic）当用户需要：
- 美化图片、改图、图生图、风格迁移（例如「把这张图改成水彩画」「美化这张图」）
- 生成图片（「生成图片」「创建一张图」「generate an image」）
- 指定模型（「用 gpt-image 生成」「用 nano-banana 改图」「用 imagen」）
- 明确说「imagen skill」「用 imagen」

其他场景：
- Frontend 需要占位图或实际图片
- 文档需要示意图、配图
- 概念/架构可视化，图标、Logo、UI 素材
- 任何需要 AI 生成/编辑图片的任务

**不要**：用户要求「美化图片」「改图」「图生图」时，勿使用 Imagic 或其它非 Imagen 的流程；应使用本 skill 的 `generate_image.py`（图生图加 `--input-image`）。

**生图前**：调用提示词主入口（由主入口做意图理解与调度）→ 把优化后的提示词给用户确认 → 确认后再执行生图（详见下方「生图前流程」）。

## 生图前流程（必读）

**在调用 `generate_image.py` 之前，必须按以下顺序执行：**

### 1. 调用主入口优化提示词

- **无需在 imagen 里单独写路由。** 提示词体系已有主入口与调度能力：
  - **intelligent-prompt-generator**：v2.0 主入口，自动识别 Portrait / Cross-Domain / Design，并做语义理解、常识推理、一致性检查。
  - **prompt-master**：按用户描述做领域分类并调度对应专家 skill（art-master、design-master、product-master、video-master 等）。
- 生图前**直接调用上述主入口之一**，把用户的口头描述交给主入口；由主入口负责理解意图、选领域、生成/优化出**可用于生图的完整提示词**。
- 不要跳过此步直接生图（除非用户明确给出完整提示词且说「直接用、不要改」）。

### 2. 展示给用户确认

- 将主入口返回的**完整提示词**清晰展示给用户。
- 明确询问用户：「以上提示词是否 OK？确认后我再生成图片。」或类似表述。
- **在用户明确确认之前，不要执行 `generate_image.py`。**

### 3. 用户确认后再生图

- 仅在用户确认（如「可以」「就这个」「生成吧」）后，再调用本 skill 的 `generate_image.py`，传入**已确认的提示词**。
- 若用户要求修改，回到步骤 1，重新交给主入口优化后再展示确认。

**例外**：用户已给出完整、可直接使用的提示词并明确说「直接用这个生成」「不要改」时，可省略步骤 1，仍建议简要展示提示词并快速确认后再生图。

---

## How It Works（技术流程）

1. 按「生图前流程」调用主入口完成提示词优化与用户确认。
2. 选定模型（GPT Image / Nano Banana）。
3. 使用**用户已确认的提示词**调用 GrsAI API。
4. 生成 PNG 并返回实际保存路径。
5. **若用户指定了输出路径/文件名**：将生成文件复制到该路径/文件名作为最终交付。

## Usage

### Python (Cross-Platform - Recommended)

```bash
# List all available models
python scripts/generate_image.py --list-models

# Basic usage (uses default Nano Banana model)
python scripts/generate_image.py "A futuristic city skyline at sunset"

# Nano Banana（默认 2K，可用 --size 覆盖）
python scripts/generate_image.py "可爱的小猫" output.png --model nano-banana --size 2K

# GPT Image (GrsAI) - Alternative model
python scripts/generate_image.py "把这张图改成水彩画风格" output.png --model gpt-image --size 1:1

# Nano Banana 图生图（支持输入图片；本地大图会自动缩小或提示）
python scripts/generate_image.py "把这张图改成水彩画风格" output.png --model nano-banana --nano-banana-model nano-banana-pro --input-image https://example.com/input.png

# Gemini 官方接口格式（GrsAI 兼容）：/v1beta/models/{model}:streamGenerateContent
python scripts/generate_image.py "Realistic hero image" output.png --api gemini-format --gemini-model nano-banana-pro --size 2K --aspect-ratio 16:9

# 多参考图组合（Gemini-format）
python scripts/compose_images.py "Apply style of first to second" out.png style.png scene.jpg --model nano-banana-pro --size 2K --aspect 16:9

# 多轮细化（Gemini-format，交互式）
python scripts/multi_turn_chat.py --output-dir ./out --model nano-banana-pro --size 2K --aspect 16:9
```

## Requirements

- `GRS_API_KEY` environment variable must be set（示例见 `.env.example`；各系统设置方式、API 详情、故障排查见 [references/setup-and-api.md](references/setup-and-api.md)）
- Python 3.6+ (uses standard library only, no pip install needed)
- Internet connection to access GrsAI API
- **图生图**：参考图直接读取原图上传，不做压缩或缩放；过大的参考图可能导致上传与生成变慢，建议用户自行缩小后再用。

## Model Selection Guide

**When to use each model:**

| Scenario | Recommended Model | Why |
|----------|-------------------|-----|
| 默认使用 | `nano-banana` | 默认模型 |
| 需要基于已有图做编辑 | `nano-banana` | 适合改图/重绘（支持输入图片 URL） |

## Best Practices (Prompt Optimization)

**与「生图前流程」一致**：生图前先调用**主入口**（`intelligent-prompt-generator` 或 `prompt-master`），由主入口做意图理解与调度，无需在 imagen 里单独写路由；将主入口返回的提示词展示给用户确认后再生图。

## API Parameters

**重要**：`gpt-image` 和 `nano-banana` 使用不同的 API 接口和参数格式，代码中已分别处理。

### GPT Image (`gpt-image`)

**接口**: `/v1/draw/completions`

**参数**（严格按照 API 文档）：
- `model` (必填): `"sora-image"` 或 `"gpt-image-1.5"`
- `prompt` (必填): 提示词
- `size` (选填): `"auto"`、`"1:1"`、`"3:2"`、`"2:3"`，默认 `"1:1"`
- `variants` (选填): `1` 或 `2`，默认 `1`（每增加一张额外消耗 50 积分）
- `urls` (选填): 参考图片 URL 数组，支持多张图片
- `webHook` (选填): 回调 URL 或 `"-1"`（轮询模式，默认）
- `shutProgress` (选填): `boolean`，关闭进度回复，默认 `false`

### Nano Banana (`nano-banana`)

**接口**: `/v1/draw/nano-banana`

**默认底层模型**：`nano-banana-pro-cl`（不指定 `--nano-banana-model` 时使用）。

**参数**（严格按照 API 文档）：
- `model` (必填): 支持模型：
  - `nano-banana-fast`
  - `nano-banana`
  - `nano-banana-pro`
  - `nano-banana-pro-vt`
  - `nano-banana-pro-cl`
  - `nano-banana-pro-vip`（只支持 1K、2K）
  - `nano-banana-pro-4k-vip`（只支持 4K）
- `prompt` (必填): 提示词
- `aspectRatio` (选填): 输出比例，支持：
  - `auto`（默认）、`1:1`、`16:9`、`9:16`、`4:3`、`3:4`、`3:2`、`2:3`、`5:4`、`4:5`、`21:9`
- `imageSize` (选填): 输出图像大小，支持：
  - `1K`（默认）、`2K`、`4K`
  - 注意：分辨率越高，生成时间越长
  - 注意：`nano-banana-pro-vip` 只支持 1K、2K；`nano-banana-pro-4k-vip` 只支持 4K
- `urls` (选填): 参考图 URL or Base64，支持多张图片
- `webHook` (选填): 回调 URL 或 `"-1"`（轮询模式，默认）
  - 填 `"-1"` 会立即返回 id，用于轮询 `/v1/draw/result`
- `shutProgress` (选填): `boolean`，关闭进度回复，直接返回最终结果，默认 `false`
  - 建议搭配 `webHook` 使用

**注意**：两个模型的参数结构完全不同，代码中已分别处理，确保参数正确传递。

## Output

Generated images are saved as PNG files. The script returns:
- Success: Path to the generated image
- Failure: Error message with details

## Output Path & Naming (IMPORTANT)

In this Cursor environment, image generation may first save into an internal cache directory.

**Default behavior (must follow):**
- If the user provides a desired output path/filename (e.g. “生成到 /path/to/A.png” or uses tool `file_path`), treat it as the **final output location**.
- After generation succeeds, **copy** the generated PNG to the requested path/name.
  - Ensure the parent directory exists (create it if needed).
  - Overwrite the destination if it already exists (user explicitly requested that exact name).

**Suggested implementation (macOS/Linux):**

```bash
# parent dir must exist (create if needed)
mkdir -p "/absolute/target/dir"

# copy generated file to final location/name
cp -f "/path/from/generator/output.png" "/absolute/target/dir/模块-改造效果图.png"
```

**Suggested implementation (Windows PowerShell):**

```powershell
New-Item -ItemType Directory -Force -Path "C:\absolute\target\dir" | Out-Null
Copy-Item -Force "C:\path\from\generator\output.png" "C:\absolute\target\dir\模块-改造效果图.png"
```

## Examples

### Frontend Development
```
User: "I need a hero image for my landing page - something abstract and tech-focused"
-> Generates and saves image, provides path for use in HTML/CSS
```

### Documentation
```
User: "Create a diagram showing microservices architecture"
-> Generates visual representation, ready for README or docs
```

### UI Assets
```
User: "Generate a placeholder avatar image for the user profile component"
-> Creates image in appropriate size for component use
```


## User-Learned Best Practices & Constraints

> **Auto-Generated Section**: This section is maintained by `skill-evolution-manager`. Do not edit manually.

### User Preferences
- 生图前先调用主入口（intelligent-prompt-generator 或 prompt-master）优化提示词，展示给用户确认后再执行 generate_image.py
- 有参考图/风格时，先解析参考图的设计语言（结构语汇、配色、光影、故事感），再写提示词，避免泛词丢掉原图味道

### Known Fixes & Workarounds
- 有参考图时若只写泛词（如 warm wooden structures）会丢掉原图核心设计语汇；需用 prompt-xray 思路从参考图提取「结构/布局」等维度，在提示词中显式写出结构语汇（如 square pillars, horizontal beams, T-junctions, railings, platforms）并点明「整张图/整座城用这一套结构搭建」
- 主体与场景要写成结构关系（如主体是「柱梁交汇处的节点」、告示板「架在横梁上」），而不只是「旁边有 XX」

### Custom Instruction Injection

**有参考图的生图三步法**：
1. **解析参考**：用 prompt-xray 思路（或等价分析）从参考图/描述提取结构语汇、配色、光影、故事感。
2. **优化提示词**：用主入口生成初版，再按解析结果改写——补全结构语汇、主体-场景关系、统一设计语言。
3. **确认后生图**：展示最终提示词（可附简短中文说明），用户确认后再调用生图。