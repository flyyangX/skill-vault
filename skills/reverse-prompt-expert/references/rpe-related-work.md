# 相关研究：Reverse Prompt Engineering (RPE)

本 skill 做**单次、可解释的维度推断**；学术/工程中的 **RPE** 做**多输出 + 迭代优化**的黑盒反推。二者互补。

---

## RPE 要点（来源：Learn Prompting）

- **目标**：仅从 LLM 的**文本输出**反推其使用的**隐藏提示词**，无需模型内部数据（logits）。
- **方法**：
  1. **One-Answer-One-Shot**：从 1 条输出推断 → 易把该条特有细节当成提示词一部分（臆造）。
  2. **Five-Answers-One-Shot**：用同一提示词下的 **5 条输出** 聚合共性再推断 → 更接近真实提示。
  3. **Five-Answers-Five-Shots**：从 5 条输出各生成 1 个候选提示，用 ROUGE-1 等与原始输出比对，选最佳。
  4. **RPEGA**：遗传算法式迭代——多候选提示 → 生成新输出 → 与原始输出比较 → 选择与变异 → 重复，直到逼近原提示。

- **特点**：无需内部访问、少量输出（如 5 条）、不训练专用模型，适合闭源模型（如 GPT-4）。
- **应用**：安全/对抗研究、从成功输出恢复高质量提示、自动化提示设计。

**参考文献**：Li & Klabjan (2025), "Reverse Prompt Engineering", [arXiv:2411.06729](https://arxiv.org/abs/2411.06729)  
**导读**：[Learn Prompting - Reverse Prompt Engineering (RPE)](https://learnprompting.org/docs/language-model-inversion/reverse-prompt-engineering)

---

## 与本 Skill 的关系

| 维度 | 本 Skill | RPE（学术/工程） |
|------|----------|-------------------|
| 输入 | 单输出或多输出（图/文/代码等） | 多文本输出（通常 5 条） |
| 方式 | 按维度可解释推断（风格/语义/约束等） | 黑盒迭代优化（遗传算法等） |
| 领域 | 图像、文本、代码、其他 | 主要为 LLM 文本 |
| 输出 | JSON + 可复用技巧 + 不确定项 | 逼近原提示的字符串 |

**可借鉴**：当用户提供**同一提示词下的多条输出**（如 3～5 条文案/摘要）时，先**聚合共性、过滤单条特有细节**，再做维度推断，可减少「单条带来的臆造」（对应 RPE 的 Five-Answers-One-Shot 思想）。若用户还能用原模型重跑候选提示并比对输出，可进一步做「候选提示 + 打分」的精炼（对应 RPE 的 Five-Answers-Five-Shots / RPEGA 思路）。

---

## VePrompts Reverse Prompt Engineer（模板型）

[VePrompts Reverse Prompt Engineer](https://veprompts.com/reverse-prompt-engineer/) 是一个**元提示**：让 LLM 根据「期望输出/行为」反推一个**系统提示词**（system prompt）。步骤为：

1. **Analyze the Goal**：把期望输出拆成 Tone（语气）、Structure（结构）、Constraints（约束）、Logic（逻辑）、Formatting（格式）。
2. **Draft the Prompt**：按 Persona（角色）、Context（上下文）、Task（任务）、Constraints（约束）、Output Format（输出格式）起草系统提示。
3. **Refine**：处理边界情况与歧义。
4. **Explain**：简要说明为何加入某条指令（如「加 Chain of Thought 以保证逻辑准确」）。

**与本 Skill 的关系**：文本逆向时，我们的维度（语气/结构/约束/任务类型）与「Analyze」对应；反推**系统提示词**时，可按 **Persona / Context / Task / Constraints / Output Format** 组织 `inferred_prompt`，并在 `dimensions` 或 `reusable_tips` 里补上 **Logic**（推理链、步骤）和 **Formatting**（段落、列表、长度）。Refine 对应我们的 `uncertainties`；Explain 对应每条 dimension 的 `inferred` 或 tips 的简短理由。
