# 智能数据定位系统使用指南

## 概述

v3.4 版本引入**智能数据定位系统**，实现"一句话启动分析"。用户只需说"分析XX销售上周数据"，系统自动完成数据查找、导出、验证全流程。

## 核心特性

✅ **AskQuestion 标准化输入**: 下拉选择销售和时间段  
✅ **智能文件查找**: 自动扫描、匹配聊天记录文件  
✅ **自动时间计算**: "上一周"/"最近一周"自动转换为具体日期  
✅ **缺失数据自动导出**: 调用 yunkecrm skill 从CRM导出  
✅ **飞书订单集成**: 自动获取该周期成交数据  
✅ **全流程自动化**: 用户只需确认关键节点

## Phase 0 详细流程

### Step 1: 用户意图识别

**使用 AskQuestion 工具**：

```python
from cursor_tools import AskQuestion

questions = [
    {
        "id": "sales_person",
        "prompt": "要分析哪位销售的数据？（可多选）",
        "options": [
            {"id": "dongannie", "label": "董安妮"},
            {"id": "huangmengfei", "label": "黄梦飞"},
            {"id": "other", "label": "其他（请在下方输入姓名）"}
        ],
        "allow_multiple": True  # 支持批量分析多个销售
    },
    {
        "id": "time_period",
        "prompt": "要分析哪个时间段的数据？",
        "options": [
            {"id": "last_week", "label": "上一周（自动计算上周一到周日）"},
            {"id": "recent_week", "label": "最近一周（最近7天）"},
            {"id": "custom", "label": "自定义时间段（请在下方输入起止日期 YYYY-MM-DD）"}
        ],
        "allow_multiple": False
    }
]

answers = AskQuestion(questions)
```

**获取结果**：
- 销售姓名：如 `"董安妮"`
- 时间段选项：如 `"last_week"`

### Step 2: 时间范围计算

**自动计算逻辑**：

```python
from datetime import datetime, timedelta

def calculate_time_range(option, custom_input=None):
    """
    根据用户选择计算时间范围
    
    Args:
        option: "last_week" | "recent_week" | "custom"
        custom_input: 自定义时间范围（如 "2026-01-01~2026-01-15"）
    
    Returns:
        (start_date, end_date): (datetime, datetime)
    """
    today = datetime.now()
    
    if option == "last_week":
        # 上一周：上周一到上周日
        # 如今天是 2026-02-03（周二），则上周是 2026-01-26（周一）~ 2026-02-01（周日）
        days_since_monday = today.weekday()  # 0=Monday, 6=Sunday
        last_monday = today - timedelta(days=days_since_monday + 7)
        last_sunday = last_monday + timedelta(days=6)
        return (last_monday, last_sunday)
    
    elif option == "recent_week":
        # 最近一周：今天往前推7天
        start_date = today - timedelta(days=7)
        end_date = today
        return (start_date, end_date)
    
    elif option == "custom":
        # 自定义：解析用户输入
        start_str, end_str = custom_input.split('~')
        start_date = datetime.strptime(start_str.strip(), "%Y-%m-%d")
        end_date = datetime.strptime(end_str.strip(), "%Y-%m-%d")
        return (start_date, end_date)
```

**示例**：

| 今天日期 | 选项 | 计算结果 |
|---------|------|---------|
| 2026-02-03（周二） | 上一周 | 2026-01-26 ~ 2026-02-01 |
| 2026-02-03（周二） | 最近一周 | 2026-01-27 ~ 2026-02-03 |
| 2026-02-03（周二） | 自定义 | 用户输入决定 |

### Step 3: 智能文件查找

**查找路径**：
```
共享仓库/02-青甜乡创学院｜乡创培训/03-成交端｜销售转化体系/03-客户跟进记录/{销售名}/聊天记录原件/
```

**查找逻辑**：

```python
import os
import re
from datetime import datetime

def find_chat_records(sales_name, start_date, end_date):
    """
    查找匹配的聊天记录文件
    
    Args:
        sales_name: 销售姓名（如 "董安妮"）
        start_date: 开始日期
        end_date: 结束日期
    
    Returns:
        List[dict]: 匹配的文件列表，按匹配度排序
    """
    base_path = f"共享仓库/.../03-客户跟进记录/{sales_name}/聊天记录原件/"
    
    if not os.path.exists(base_path):
        return []
    
    files = [f for f in os.listdir(base_path) if f.endswith('.xlsx')]
    
    matches = []
    for filename in files:
        # 提取文件名中的日期范围
        # 格式：YYYYMMDD-YYYYMMDD-{销售名}.xlsx
        match = re.match(r'(\d{8})-(\d{8})-.*\.xlsx', filename)
        if not match:
            continue
        
        file_start = datetime.strptime(match.group(1), "%Y%m%d")
        file_end = datetime.strptime(match.group(2), "%Y%m%d")
        
        # 计算匹配类型
        match_type = calculate_match_type(
            file_start, file_end, 
            start_date, end_date
        )
        
        if match_type:
            file_info = {
                "filename": filename,
                "filepath": os.path.join(base_path, filename),
                "file_start": file_start,
                "file_end": file_end,
                "match_type": match_type,
                "size_mb": os.path.getsize(os.path.join(base_path, filename)) / 1024 / 1024
            }
            matches.append(file_info)
    
    # 按匹配度排序：完全匹配 > 包含匹配 > 部分匹配
    priority = {"exact": 1, "contains": 2, "partial": 3}
    matches.sort(key=lambda x: priority[x["match_type"]])
    
    return matches

def calculate_match_type(file_start, file_end, target_start, target_end):
    """
    计算文件与目标时间范围的匹配类型
    
    Returns:
        "exact": 完全匹配（文件范围 = 目标范围）
        "contains": 包含匹配（文件范围 ⊇ 目标范围）
        "partial": 部分匹配（文件范围 ∩ 目标范围 ≠ 空）
        None: 不匹配
    """
    # 完全匹配
    if file_start == target_start and file_end == target_end:
        return "exact"
    
    # 包含匹配（文件范围完全包含目标范围）
    if file_start <= target_start and file_end >= target_end:
        return "contains"
    
    # 部分匹配（有交集）
    if not (file_end < target_start or file_start > target_end):
        return "partial"
    
    return None
```

**匹配示例**：

| 文件范围 | 目标范围 | 匹配类型 | 说明 |
|---------|---------|---------|------|
| 2026-01-26 ~ 2026-02-01 | 2026-01-26 ~ 2026-02-01 | exact | 完全相同 ✅ |
| 2026-01-20 ~ 2026-02-10 | 2026-01-26 ~ 2026-02-01 | contains | 文件包含目标 ✅ |
| 2026-01-27 ~ 2026-01-31 | 2026-01-26 ~ 2026-02-01 | partial | 部分重叠 ⚠️ |
| 2026-01-01 ~ 2026-01-15 | 2026-01-26 ~ 2026-02-01 | - | 无交集 ❌ |

**展示结果**：

```
✅ 找到聊天记录文件：

推荐：20260127-20260202-董安妮.xlsx
  - 匹配类型：完全匹配
  - 文件大小：2.3 MB
  - 时间范围：2026-01-26 ~ 2026-02-01
  - 预计对话数：约 500+ 条

使用这个文件吗？
```

### Step 4: 缺失数据自动导出

**触发条件**：
- Step 3 未找到任何匹配的文件

**执行流程**：

1. **提示用户**：
   ```
   ❌ 未找到 {时间段} 的聊天记录文件
   
   💡 我将自动从云客CRM导出，需要您确认：
   1. 要导出的销售微信号：{sales_name}
   2. 时间范围：{start_date} ~ {end_date}
   
   确认导出？
   ```

2. **调用 yunkecrm skill**：
   ```bash
   # 使用交互式模式导出
   /yunkecrm
   
   # 或使用命令行模式（如已配置）
   bash /path/to/yunkecrm/scripts/export_wechat_chats.sh \
     -s {start_date} \
     -e {end_date} \
     -w {wechat_account}
   ```

3. **监控导出进度**：
   ```
   🔄 正在导出聊天记录...
   
   进度：
   - [✓] 登录CRM
   - [✓] 选择微信号：{wechat_account}
   - [✓] 筛选客户（最近沟通时间：{start_date} ~ {end_date}）
   - [✓] 导出记录...
   - [✓] 下载文件...
   - [✓] 移动到目标目录
   
   ✅ 导出完成！
   ```

4. **验证导出结果**：
   ```python
   def verify_export(filepath):
       """验证导出的文件是否正常"""
       if not os.path.exists(filepath):
           return False, "文件不存在"
       
       file_size = os.path.getsize(filepath) / 1024  # KB
       if file_size < 10:
           return False, "文件太小（<10KB），可能导出失败"
       
       # 尝试读取Excel文件
       try:
           import pandas as pd
           df = pd.read_excel(filepath)
           row_count = len(df)
           
           if row_count == 0:
               return False, "文件为空"
           
           return True, f"验证通过：{row_count} 条记录，{file_size:.1f} KB"
       except Exception as e:
           return False, f"文件读取失败：{str(e)}"
   ```

5. **展示结果**：
   ```
   ✅ 导出完成：
   
   文件路径：共享仓库/.../董安妮/聊天记录原件/20260127-20260202-董安妮.xlsx
   文件大小：2.3 MB
   对话记录：523 条
   
   数据看起来正常吗？
   ```

### Step 5: 飞书订单数据获取

**自动执行脚本**：
```bash
cd /Users/xiayanghui/.cursor/skills/qingtian-sales-analysis/scripts
python feishu_bitable_fetcher.py
```

**输出解析**：
```python
import json

def parse_feishu_orders(json_path, start_date, end_date):
    """
    解析飞书订单JSON，筛选指定时间范围的订单
    
    Args:
        json_path: JSON文件路径
        start_date: 开始日期
        end_date: 结束日期
    
    Returns:
        List[dict]: 该时间段的订单列表
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    orders = []
    for record in data['records']:
        fields = record['fields']
        
        # 解析订单日期（Unix时间戳毫秒）
        order_timestamp = fields.get('订单日期', 0) / 1000
        order_date = datetime.fromtimestamp(order_timestamp)
        
        # 筛选时间范围
        if start_date <= order_date <= end_date:
            order_info = {
                "order_no": fields.get('订单编号', 'N/A'),
                "customer": ', '.join(fields.get('客户名称', [])),
                "product": fields.get('购买产品', 'N/A'),
                "amount": fields.get('成交金额', 0),
                "main_sales": ', '.join([s['name'] for s in fields.get('主要销售', [])]),
                "assist_sales": ', '.join([s['name'] for s in fields.get('协助销售', [])]),
                "note": fields.get('备注', ''),
                "order_date": order_date
            }
            orders.append(order_info)
    
    return orders
```

**展示格式**：
```
📊 飞书订单数据获取成功：

该周期（2026-01-26 ~ 2026-02-01）共 5 单成交，总金额 ¥25,000：

1. 凤凰颈 汪芳 - 一对一咨询1688 - ¥1,688 - 董安妮
2. 陕西安康徐兴刚 - 陪跑服务150000起 - ¥50,000 - 李坤（协助：董安妮）
3. 班门石府石军 - 一对一咨询1688 - ¥1,688 - 黄梦飞
4. 邢豪 - 陪跑服务150000起 - ¥38,800 - 黄梦飞（协助：陈少孟）
5. 买木果 - Level 3 - ¥25,108 - 陈少孟

这些成交数据准确吗？有需要补充或修正的吗？
```

**容错处理**：
- 如飞书API失败（403权限错误、网络超时等）
- 回退到手动询问：
  ```
  ⚠️  飞书订单数据获取失败：{错误信息}
  
  请手动提供该周期的成交客户信息：
  - 客户名称
  - 成交金额
  - 购买产品
  ```

### Step 6: 特殊排除确认

**询问用户**：
```
有没有需要特别排除的客户？
（如内部人员、测试账号、非目标客户）

示例：
- 内部人员：青甜团队成员、合作伙伴
- 测试账号：用于测试的虚拟客户
- 非目标客户：汽车服务、推销等无关行业
```

**记录位置**：
```
/Users/xiayanghui/.cursor/skills/qingtian-sales-analysis/references/exclusion-lists.md
```

**更新格式**：
```markdown
### 董安妮

#### 本周期成交客户（2026-01-26 ~ 2026-02-01）
- 凤凰颈 汪芳 - ¥1,688
- （其他成交客户...）

#### 内部人员
- 青甜小帮手
- 测试账号001

#### 非目标客户
- XX汽车服务
- XX推销
```

## 完整流程示例

### 用户操作：
```
用户：分析董安妮上周的销售数据
```

### 系统执行：

```
🚀 青甜销售分析 v3.4 启动

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📋 Phase 0: 智能数据定位
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[Step 1: 用户意图识别]

请选择：

Q1: 要分析哪位销售的数据？
  ○ 董安妮
  ○ 黄梦飞
  ○ 李坤
  ○ 陈少孟

Q2: 要分析哪个时间段的数据？
  ○ 上一周（2026-01-26 ~ 2026-02-01）
  ○ 最近一周（2026-01-27 ~ 2026-02-03）
  ○ 自定义时间段

[用户选择]
✓ 董安妮
✓ 上一周（2026-01-26 ~ 2026-02-01）

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[Step 2: 智能文件查找]

正在扫描：共享仓库/.../董安妮/聊天记录原件/

✅ 找到 1 个匹配文件：

推荐：20260127-20260202-董安妮.xlsx
  - 匹配类型：完全匹配 ✨
  - 文件大小：2.3 MB
  - 时间范围：2026-01-26 ~ 2026-02-01
  - 预计对话数：约 500+ 条

使用这个文件吗？ [是/否]

[用户确认] ✓ 是的

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[Step 3: 飞书订单数据获取]

🔄 正在连接飞书Open API...
✅ 访问令牌获取成功
✅ 获取客户表数据（500条）
✅ 获取订单表数据（13条）
✅ 关联客户名称完成

📊 该周期（2026-01-26 ~ 2026-02-01）共 5 单成交，总金额 ¥25,000：

1. 凤凰颈 汪芳 - 一对一咨询1688 - ¥1,688 - 董安妮
2. （其他订单...）

这些数据准确吗？ [是/否]

[用户确认] ✓ 是的

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

[Step 4: 特殊排除确认]

有没有需要特别排除的客户？ [输入客户名或"无"]

[用户输入] 无

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

✅ Phase 0 完成！开始数据分析...

📊 Phase 1: 数据准备
🔄 Phase 2: 脚本处理
🤖 Layer 2: AI验证（子代理）
📝 Layer 3: 报告生成（子代理）
💾 收尾处理

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✨ 分析完成！
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

报告已保存：
共享仓库/.../董安妮/分析报告/青甜｜20260127-20260202-销售分析报告（董安妮）.md
```

## 错误处理

### 错误1: 找不到销售文件夹

**错误信息**：
```
❌ 错误：未找到销售"{sales_name}"的文件夹
路径：共享仓库/.../03-客户跟进记录/{sales_name}/

可能原因：
1. 销售姓名拼写错误
2. 该销售还没有创建文件夹
```

**解决方案**：
```
请确认销售姓名，或手动创建文件夹：
mkdir -p "共享仓库/.../03-客户跟进记录/{sales_name}/聊天记录原件"
```

### 错误2: yunkecrm 导出失败

**错误信息**：
```
❌ CRM导出失败：{错误信息}

可能原因：
1. CRM登录失败（账号密码错误）
2. 网络连接问题
3. 微信号不存在或未绑定
```

**解决方案**：
```
请手动提供聊天记录文件：
1. 登录云客CRM (https://crm.yunkecn.com/)
2. 导出 {start_date} ~ {end_date} 的聊天记录
3. 将文件保存到：
   共享仓库/.../董安妮/聊天记录原件/YYYYMMDD-YYYYMMDD-董安妮.xlsx
4. 回复"已准备好"继续分析
```

### 错误3: 飞书API失败

**错误信息**：
```
⚠️  飞书订单数据获取失败：HTTP 403 权限不足

可能原因：
1. 飞书应用权限不足
2. 未在表格中添加应用
```

**解决方案**：
```
回退到手动输入模式：

请提供该周期的成交客户信息：
示例：
- 客户A - 产品X - ¥1000
- 客户B - 产品Y - ¥2000

或者修复飞书权限：
1. 打开飞书多维表格
2. 左上角 "..." → 添加文档应用
3. 添加"青甜数据导出工具"
```

## 技术要点

### 1. AskQuestion 最佳实践

**DO**:
- ✅ 使用下拉选择，避免自由输入
- ✅ 提供默认选项（如"上一周"）
- ✅ 选项文字清晰易懂
- ✅ 支持"其他"选项兜底

**DON'T**:
- ❌ 问题太多（不超过3个）
- ❌ 选项太多（不超过5个）
- ❌ 问题含糊不清

### 2. 时间计算准确性

**关键点**:
- 使用 MCP Time Server 获取当前时间
- 明确时区（Asia/Shanghai）
- 考虑边界情况（如周日算上周还是本周）

### 3. 文件名解析鲁棒性

**考虑多种命名格式**:
- `20260127-20260202-董安妮.xlsx` ✅
- `20260127-20260202董安妮.xlsx` ✅
- `董安妮-20260127-20260202.xlsx` ✅
- `董安妮聊天记录_20260127_20260202.xlsx` ✅

### 4. 进度反馈

**原则**:
- 每个步骤都要有进度提示
- 长时间操作显示进度条或状态
- 完成后明确提示

### 5. 容错设计

**策略**:
- 每个步骤都有备选方案
- API失败回退到手动模式
- 提供清晰的错误信息和解决方案

## 后续优化方向

### v3.5 计划

1. **智能补全时间段**
   - 用户输入"上周"自动补全为具体日期
   - 支持自然语言："本月"、"最近两周"

2. **批量分析**
   - 一次分析多个销售
   - 生成团队对比报告

3. **历史数据快速访问**
   - "重新分析上次的数据"
   - "对比上两周的数据"

4. **更智能的文件匹配**
   - 支持模糊匹配（如日期差1-2天）
   - 自动合并多个文件

---

*文档版本: 1.0 | 创建时间: 2026-02-03*
