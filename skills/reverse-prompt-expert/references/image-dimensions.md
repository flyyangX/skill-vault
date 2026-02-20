# 图像领域 - 逆向提示词维度

用于从「输出图」或「输入图 + 输出图」反推生图/图生图提示词时的分析维度与技巧。

---

## 1. 风格与艺术方向

| 观察点 | 反推提示词可能包含 | 示例关键词 |
|--------|--------------------|------------|
| 视角 | 等距/俯视/平视/透视 | `isometric`, `top-down`, `eye level` |
| 画风 | 卡通/写实/插画/像素/水墨 | `cartoon`, `photorealistic`, `illustration`, `pixel art` |
| 气质 | 可爱/呆萌/严肃/奇幻 | 中文气质词如「呆呆的」「治愈」「赛博」等 |
| 细节密度 | 极简/丰富/噪点 | `minimalist`, `detailed`, `busy scene` |

**技巧**：短句里的气质词（呆呆、可爱、神秘）常决定整体风格走向，不必显式写英文风格 tag。

---

## 2. 语义与双关

| 观察点 | 反推逻辑 | 示例 |
|--------|----------|------|
| 主体物在输出中的角色 | 输入中的「单物」可能被扩展为场景中的元素（如柱→支撑建筑的雕塑） | 一根柱子 → 树屋的支撑柱/石像鬼 |
| 同音/近义扩展 | 中文同音（柱/局/帖）或英文 pun 导致主题扩展 | 「柱子」→ 邮**局**、POST、邮局场景 |
| 已知一句提示词 | 逐词对应到输出的视觉元素，找出「字面」与「联想」两路 | 「呆呆的」→ 卡通热闹；「柱子」→ 建筑 + 邮局 |

**技巧**：图生图时，输入图提供主体与色调，文字提示词提供语义扩展与风格；两者共同决定输出。

---

## 3. 颜色与材质

| 观察点 | 反推提示词 | 示例 |
|--------|------------|------|
| 主色 | 主物体颜色常成为整幅主色 | 黄柱 → 黄/橙木屋 |
| 背景色 | 背景/环境色 | 绿植 → 丛林、树叶、绿色点缀 |
| 材质词 | 粗糙/光滑/木质/金属/玻璃 | `wooden`, `rough`, `weathered`, `glossy` |

**技巧**：有参考图时，颜色与材质常由图隐式提供，提示词未必重复写；逆向时标出「来自图」与「来自文」。

---

## 4. 构图与布局

| 观察点 | 反推提示词 | 示例 |
|--------|------------|------|
| 主体位置 | 居中/偏左/偏右/三分 | `centered`, `rule of thirds` |
| 景深 | 虚化背景/全清晰 | `shallow depth of field`, `bokeh` |
| 输入图主体在新图中的角色 | 从「单物特写」变为「场景中的一部分」 | 柱+栏 → 建筑支撑结构 |

---

## 5. 光影与氛围

| 观察点 | 反推提示词 | 示例 |
|--------|------------|------|
| 光源方向 | 顶光/侧光/逆光 | `sunlight from top right`, `rim light` |
| 氛围 | 明媚/阴郁/霓虹/自然 | `golden hour`, `overcast`, `neon`, `natural daylight` |
| 灯光类型 | 自然光/影棚光/戏剧光/柔和环境光 | `natural`, `studio quality`, `dramatic`, `soft ambient` |

---

## 6. 材质属性（Material Properties）

| 观察点 | 反推提示词 | 示例 |
|--------|------------|------|
| 皮肤质感 | 毛孔、自然瑕疵、肤色多样性 | `pores`, `natural imperfections`, `ethnic diversity` |
| 织物细节 | 纱线纹理、真实垂坠、磨损痕迹 | `thread patterns`, `realistic drape`, `wear indicators` |
| 表面质感 | 划痕、包浆、氧化、自然不规则 | `scratches`, `patina`, `authentic oxidation`, `natural irregularities` |
| 透明度 | 折射、表面反射 | `accurate refraction`, `surface interactions` |

---

## 7. 环境因素（Environmental Factors）

| 观察点 | 反推提示词 | 示例 |
|--------|------------|------|
| 大气条件 | 距离雾霾、天气效果、湿度 | `distance haze`, `weather effects`, `humidity` |
| 时间/季节 | 光照条件、季节元素、温度暗示 | `lighting conditions`, `seasonal elements`, `temperature cues` |
| 粒子效果 | 尘埃、水汽、大气纵深 | `dust`, `moisture`, `atmospheric depth` |

---

## 8. 构图控制（Composition Controls）

| 观察点 | 反推提示词 | 示例 |
|--------|------------|------|
| 透视 | 自然人眼视觉、摄影构图法则 | `natural human vision`, `photography composition rules` |
| 取景 | 三分法、黄金分割、专业机位 | `rule of thirds`, `golden ratio`, `professional positioning` |
| 主体摆放 | 平衡、美学布局 | `balanced`, `aesthetically pleasing arrangement` |

---

## 9. 质量关键词（Quality Keywords）

逆向时留意输出是否体现以下特征，推断提示词可能用了哪些：

| 倾向包含 | 倾向避免 |
|----------|----------|
| `hyperrealistic`, `photographic quality`, `natural lighting`, `authentic textures` | `digital artifacts`, `unrealistic proportions`, `oversaturated colors` |
| 可参考风格：`National Geographic`, `professional photography standards` | 可反推 negative prompt 可能写了什么 |

---

## 输出格式

**优先 JSON**：结构见 [output-schema.md](output-schema.md)，`domain: "image"`，`domain_extras` 用 image 扩展。便于直接传给下游 AI 或 API。

**Gemini Nano Banana 专用**：当用户明确要用于 Nano Banana / Gemini 生图时，可输出 `nano_banana_json` 格式，结构见 [output-schema.md](output-schema.md) 的 domain_extras.image 扩展。该格式按 CORE STRUCTURE、STYLE DEFINITION、TECHNICAL SPECIFICATIONS、MATERIAL PROPERTIES、ENVIRONMENTAL FACTORS、COMPOSITION CONTROLS、QUALITY KEYWORDS 等逻辑区块组织，便于直接粘贴到 Nano Banana 获得最佳效果。

可选 MD（给人读）时可用下面模板：

```markdown
## 推断的提示词
- 中文：（一句或分段）
- 英文：（可选）
## 维度拆解 / 可复用技巧 / 不确定项
…
```
