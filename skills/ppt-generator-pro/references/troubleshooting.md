# 常见问题修复

## 问题0：JSON 语法错误（最常见！）

**症状**：
- `JSONDecodeError: Expecting ',' delimiter`
- `Expecting property name enclosed in double quotes`

**最常见原因**：content 字段内包含中文引号 `""`

```json
// ❌ 错误：中文引号会破坏JSON结构
"content": "说"你好"给客户"

// ✅ 正确：用【】替代中文引号
"content": "说【你好】给客户"
```

**其他常见错误**：

| 错误 | 原因 | 修复 |
|-----|------|-----|
| `Expecting ','` | 最后一个元素后多了逗号 | 删除末尾逗号 |
| `Invalid control character` | 字符串内有换行 | 用 `\n` 替代 |
| `Unexpected token` | 字符串内有未转义的 `"` | 用 `\"` 或【】 |

**验证命令**：
```bash
python3 -c "import json; json.load(open('pages_structure.json')); print('✅ OK')"
```

**批量修复脚本**：
```python
# 修复content字段内的中文引号
with open('pages_structure.json', 'r') as f:
    lines = f.readlines()

new_lines = []
for line in lines:
    if '"content":' in line:
        start = line.find('"content": "') + len('"content": "')
        end = line.rfind('"')
        if start < end:
            before, value, after = line[:start], line[start:end], line[end:]
            value = value.replace('"', '【').replace('"', '】')
            line = before + value + after
    new_lines.append(line)

with open('pages_structure.json', 'w') as f:
    f.writelines(new_lines)
```

---

## 问题0.5：batch_prompts_full.txt 格式错误（v2.4修复）

**症状**：
- 批量生成时报错或只生成部分图片
- batch 文件中 prompt 被拆成多行

**原因**：
imagen batch 文件按行读取，prompt 中的换行符会导致一个任务被拆成多行。

**已修复**（batch_generate_direct.py v2.4）：
- 换行符 `\n` → 空格
- TAB → 空格
- 压缩多余空格

**batch 文件正确格式**：
```
/path/slide_01.png	你是一位专家级设计师，请生成... 视觉风格... 配色方案...
/path/slide_02.png	你是一位专家级设计师，请生成... 视觉风格... 配色方案...
```
每行一个任务，用 TAB 分隔路径和 prompt，prompt 内无换行。

---

## 问题1：批量生成的PPT内容不完整

**症状**：
- 生成的PPT只有标题，没有具体内容要点
- 页面风格不一致
- 提示词太简单（只有几十个字符）

**原因**：
错误地简化了提示词。正确的提示词应该是 **1500-2000 字符**，包含完整的风格指导、配色方案、内容要点、版式特征。

**正确做法**：
```python
# ✅ 直接使用 all_prompts.json 中的完整提示词
with open('all_prompts.json') as f:
    prompts = json.load(f)
for item in prompts:
    full_prompt = item['prompt']  # 完整提示词
```

---

## 问题2：提示词格式被破坏

**症状**：
- 提示词中的换行符被删除
- 结构化信息丢失

**原因**：
错误地替换了换行符：
```python
prompt_text = prompt.replace('\n', ' ')  # ❌ 破坏了提示词结构！
```

**正确做法**：
```python
# ✅ 保持原始格式，只转义TAB
prompt_text = prompt.replace('\t', '    ')
```

---

## 问题3：没有先生成demo就直接批量生成

**教训**：
1. **先生成 2-3 页 demo** → 用户确认效果
2. **用户满意后** → 批量生成剩余页面
3. **支持重新生成** → 某几页不满意可以单独重新生成

```bash
# 1. 先生成demo
python3 batch_generate_direct.py all_prompts.json ./output --start-page 1 --end-page 3

# 2. 确认后生成剩余
python3 batch_generate_direct.py all_prompts.json ./output --start-page 4 --end-page 14

# 3. 重新生成某几页
python3 batch_generate_direct.py all_prompts.json ./output --start-page 5 --end-page 7
```

---

## 问题4：中文内容被拆分成单个字符（v2.3已修复）

**症状**：
- 提示词中的内容变成单个汉字：`- 诊\n- 断\n- 流\n- 程`
- 明明传入了完整的内容字符串，但输出时被逐字拆开

**原因**：
`generate_prompts.py` 脚本假设 `content` 字段是列表，用 `for item in content` 遍历。
传入字符串时，Python 会逐字符遍历。

**已修复代码**：
```python
def parse_content(content):
    if isinstance(content, str):
        return content  # 字符串直接返回
    if isinstance(content, list):
        return '\n'.join(f"• {item}" for item in content)
    return ""
```

**预防措施**：
`content` 字段推荐使用字符串格式：

```json
{
  "page_num": 3,
  "type": "process",
  "title": "诊断流程",
  "content": "Step 1：展示基本数据\n发布内容数、总播放\n\nStep 2：展示最好的作品\n为什么好？"
}
```
