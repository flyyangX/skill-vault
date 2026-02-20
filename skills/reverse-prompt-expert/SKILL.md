---
name: reverse-prompt-expert
description: "逆向提示词专家：从输出反推提示词/指令。Use when user asks to 解析/逆向/反推 提示词、图转提示词、从结果推断指令、分析「这张图/这段文/这段代码是怎么被 prompt 出来的」；适用于生图（含图生图）、文本生成、代码生成、音乐/视频描述等任意「输出→提示」场景。"
---

# Reverse Prompt Expert - 逆向提示词专家

从任意输出（图像、文本、代码等）反推可能产生该结果的提示词或指令，并提取可复用的「如何做 X」知识。

---

## 何时使用

- 用户提供**输出**（或输入+输出对），要求解析/逆向/反推「用了什么提示词/指令」
- 用户说：图转提示词、解析提示词、反推 prompt、这段是怎么生成的、分析生成逻辑
- 场景包括但不限于：**生图**（文生图、图生图）、**文本生成**（文风、结构、约束）、**代码生成**（任务描述、模式）、其他创意输出

---

## 工作流

### Step 1：识别领域与输入类型

根据用户提供的材料判断领域：

| 领域 | 典型输入 | 参考文档 |
|------|----------|----------|
| **图像** | 单图、或「图 A + 图 B（由 A 生成）」、或图 + 已知一句提示词 | [references/image-dimensions.md](references/image-dimensions.md) |
| **文本** | 一段 LLM 生成的文字（邮件、文案、摘要等） | [references/text-dimensions.md](references/text-dimensions.md) |
| **代码** | 一段生成代码或代码片段 | [references/code-dimensions.md](references/code-dimensions.md) |
| **其他** | 音频描述、视频脚本、配置等 | 按「结构 + 风格 + 约束」三轴拆解 |

若用户未明确领域，根据输出类型自动选；若跨领域（如「图 + 配文」），先主领域再顺带另一轴。

**多输出时的处理**：若用户提供**同一提示词下的多条输出**（如 3～5 条文案、摘要、或同一图生图的多张结果），先**聚合共性、过滤单条特有细节**再推断，可减少单条带来的臆造（对应 [RPE 的 Five-Answers-One-Shot](references/rpe-related-work.md)）。文本领域尤其适用。

### Step 2：按领域执行逆向分析

- **图像**：读取 [references/image-dimensions.md](references/image-dimensions.md)，按风格、语义、颜色、材质、构图、光影、材质属性、环境因素、构图控制、质量关键词等维度观察输出（及可选输入图），推断显式/隐式提示词与双关、迁移规律。若用户目标为 Nano Banana，输出 `nano_banana_json`。
- **文本**：读取 [references/text-dimensions.md](references/text-dimensions.md)，按语气、结构、约束、格式推断指令（角色、任务、禁止项、长度等）。
- **代码**：读取 [references/code-dimensions.md](references/code-dimensions.md)，按任务目标、抽象层级、命名与注释推断自然语言任务描述与约束。

### Step 3：输出结构化结果

**优先输出 JSON**（便于传给下游 AI、API 或脚本），Schema 见 [references/output-schema.md](references/output-schema.md)。**当 domain=image 且用户目标为 Gemini Nano Banana 生图时**，可额外输出 `nano_banana_json` 格式（见 output-schema 的 Nano Banana JSON 格式），直接可粘贴到 Nano Banana 获得最佳效果。

JSON 须包含：

1. **domain**：领域（image / text / code / other）
2. **inferred_prompt**：推断的提示词/指令（primary 必填，zh/en 按需）
3. **dimensions**：各维度「观察到什么 → 反推可能写了什么」
4. **reusable_tips**：可迁移到同领域的技巧（字符串数组）
5. **uncertainties**：不确定项（可为空数组）
6. **domain_extras**：可选，领域专用字段

输出顺序：先完整 JSON 块，再视需要补简短 MD 给人读。若用户明确要「可读版/笔记用」，可再整理成 MD 或「如何控制 X」知识卡片。

---

## 原则

- **从输出反推**：不臆造，每个推断尽量对应输出中的可指认特征。
- **多义与双关**：尤其对图像/短文案，显式考虑同音、近义、文化梗带来的扩展（如「柱子」→ 邮局/post）。
- **跨领域一致**：风格/结构/约束 三轴在任意领域都可作为最小分析框架。
- **可复用优先**：结论尽量写成「下次要类似结果可以怎么写」的句式。
- **单条局限**：单条输出推断易把该条特有细节当成提示词一部分；有多条时先聚合共性（见上「多输出时的处理」）。

---

## 与 RPE 的关系

本 skill 做**单次、可解释的维度推断**（风格/语义/约束等）；学术/工程中的 [Reverse Prompt Engineering (RPE)](references/rpe-related-work.md) 用**多输出 + 迭代优化**（如遗传算法 RPEGA）做黑盒反推。二者互补：我们偏可解释、多领域（含图像/代码）；RPE 偏文本、高精度逼近原提示。详见 [references/rpe-related-work.md](references/rpe-related-work.md)。

---

## 参考资料

- **输出格式**：JSON Schema 与示例见 [references/output-schema.md](references/output-schema.md)（优先 JSON，便于传下游 AI）
- **相关研究**：RPE 多输出与迭代优化、VePrompts 模板型反推见 [references/rpe-related-work.md](references/rpe-related-work.md)（[Learn Prompting - RPE](https://learnprompting.org/docs/language-model-inversion/reverse-prompt-engineering)、[VePrompts Reverse Prompt Engineer](https://veprompts.com/reverse-prompt-engineer/)、[Li & Klabjan 2025](https://arxiv.org/abs/2411.06729)）
- **图像逆向**：维度与示例见 [references/image-dimensions.md](references/image-dimensions.md)
- **文本逆向**：维度与示例见 [references/text-dimensions.md](references/text-dimensions.md)
- **代码逆向**：维度与示例见 [references/code-dimensions.md](references/code-dimensions.md)
