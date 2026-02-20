# 逆向结果 - JSON 输出规范

下游 AI、API 或脚本可直接解析 JSON，无需再解析 Markdown。**优先输出 JSON**；仅在用户明确要「可读版」时再补 MD。

---

## 通用 Schema（所有领域）

```json
{
  "domain": "image | text | code | other",
  "inferred_prompt": {
    "primary": "推断的主提示词/指令（可直接复用）",
    "zh": "中文版（可选）",
    "en": "英文版（可选）"
  },
  "dimensions": [
    {
      "name": "维度名（如 style / semantic / color）",
      "observed": "输出中观察到的特征",
      "inferred": "反推的提示词/指令可能写法"
    }
  ],
  "reusable_tips": [
    "可复用技巧 1：下次要类似结果可以…",
    "可复用技巧 2：…"
  ],
  "uncertainties": [
    "不确定项 1：模型可能自由发挥的部分",
    "不确定项 2：…"
  ],
  "domain_extras": {}
}
```

- **domain**：必填，用于下游路由或筛选。
- **inferred_prompt**：必填；`primary` 必填，`zh`/`en` 按需。
- **dimensions**：必填，数组；每项为「观察到什么 → 反推可能写了什么」。
- **reusable_tips**：必填，字符串数组，可迁移到同领域的规律。
- **uncertainties**：必填，可为空数组。
- **domain_extras**：可选，领域专用字段（见下）。

---

## 领域扩展（domain_extras）

### domain = "image"

```json
"domain_extras": {
  "style": { "view": "isometric", "mood": "呆呆/可爱", "keywords": ["cartoon", "…"] },
  "semantic_puns": ["柱子 → 邮局/post"],
  "color_source": "from_image | from_text | both",
  "composition": "主体角色简述"
}
```

**nano_banana_json**（可选）：当用户明确要用于 Gemini Nano Banana 生图时，在根级添加此字段，输出符合 Nano Banana 最佳实践的 JSON 结构，可直接粘贴使用。Schema 见下方「Nano Banana JSON 格式」。

---

## Nano Banana JSON 格式（domain=image 时可选）

当 `domain: "image"` 且用户目标为 Nano Banana / Gemini 生图时，可额外输出 `nano_banana_json` 字段，按以下逻辑区块组织：

```json
{
  "core_structure": {
    "subject": "主体描述",
    "visual_elements": ["元素1", "元素2"]
  },
  "style_definition": {
    "primary_style": "photorealistic | cinematic | documentary",
    "rendering_quality": ["hyperrealistic", "detailed", "high-resolution"],
    "surface_textures": ["authentic material properties", "natural wear patterns"],
    "lighting": "natural | studio quality | dramatic | soft ambient"
  },
  "technical_specifications": {
    "camera": ["depth of field", "focal length", "aperture effects", "exposure"],
    "resolution": "high definition minimum | professional quality",
    "rendering": ["anti-aliasing", "noise levels", "color depth standards"],
    "physics_accuracy": ["gravity effects", "structural believability"]
  },
  "material_properties": {
    "skin": ["pores", "natural imperfections", "ethnic diversity"],
    "fabric": ["thread patterns", "realistic drape", "wear indicators"],
    "surfaces": ["scratches", "patina", "authentic oxidation", "natural irregularities"],
    "transparency": ["accurate refraction", "surface interactions"]
  },
  "environmental_factors": {
    "atmospheric": ["distance haze", "weather effects", "humidity"],
    "time_season": ["lighting conditions", "seasonal elements", "temperature cues"],
    "particles": ["dust", "moisture", "atmospheric depth"]
  },
  "composition_controls": {
    "perspective": "natural human vision | photography composition rules",
    "framing": ["rule of thirds", "golden ratio", "professional positioning"],
    "subject_placement": "balanced | aesthetically pleasing arrangement"
  },
  "quality_keywords": {
    "include": ["hyperrealistic", "photographic quality", "natural lighting", "authentic textures"],
    "avoid": ["digital artifacts", "unrealistic proportions", "oversaturated colors"],
    "reference": ["National Geographic", "professional photography standards"]
  }
}
```

- 各区块按图像实际特征填写，不必全部填满；无观察到的维度可省略。
- `quality_keywords.avoid` 可作为 negative prompt 参考。

### domain = "text"

```json
"domain_extras": {
  "role": "推断的角色/身份",
  "tone": "formal | casual | …",
  "structure": "段落/列表/长度等",
  "constraints": ["禁止项或约束 1", "…"]
}
```

### domain = "code"

```json
"domain_extras": {
  "task_type": "工具函数 | 组件 | 脚本",
  "input_output": "输入输出形态简述",
  "stack": ["TypeScript", "React", "…"],
  "constraints": ["只用标准库", "加 JSDoc", "…"]
}
```

### domain = "other"

按需放键值，保持扁平、可序列化即可。

---

## 输出顺序建议

1. 先输出 **JSON 块**（完整且合法 JSON），便于复制或管道传给下游。
2. 若用户需要人类可读版，再在 JSON 后补 **简短 MD 摘要**（推断的提示词 + 3～5 条技巧 + 不确定项）。

---

## 示例（图像领域，片段）

```json
{
  "domain": "image",
  "inferred_prompt": {
    "primary": "一个呆呆的柱子",
    "zh": "一个呆呆的柱子",
    "en": "A silly post/pillar, isometric cartoon treehouse post office in jungle"
  },
  "dimensions": [
    { "name": "style", "observed": "等距卡通、拟人动物、热闹", "inferred": "「呆呆的」→ 气质词驱动风格" },
    { "name": "semantic", "observed": "邮局、POST、包裹", "inferred": "「柱子」双关 → 邮局/post 主题扩展" }
  ],
  "reusable_tips": [
    "气质词（呆呆/可爱）→ 卡通风格，不必显式写 cartoon",
    "中文同音/近义（柱/局/帖）→ 模型会做主题扩展"
  ],
  "uncertainties": ["具体动物种类、建筑层数可能随模型自由发挥"],
  "domain_extras": {
    "style": { "view": "isometric", "mood": "呆呆/可爱", "keywords": ["cartoon", "whimsical"] },
    "semantic_puns": ["柱子 → 邮局/post"],
    "color_source": "both"
  }
}
```
