---
name: yunkecrm
description: Automated batch export of WeChat chat records from Yunke CRM system (yunkecn.com). Use when the user needs to export WeChat conversation history from Yunke CRM, filter customers by date range, download chat records from multiple WeChat accounts under an organization, or archive exported files by sales representative. Supports interactive configuration and command-line parameters. Ideal for scenarios like "export sales chat records for last week", "batch export chat history from Jan 26 to Feb 1", or "download WeChat records for Qingtian Rural Innovation organization".
---

# CRM 微信聊天记录批量导出

自动化导出 CRM 系统中指定组织下所有微信号的聊天记录，按日期范围筛选客户，自动识别销售人员并归档。

## 核心功能

1. **🔐 自动登录**：可配置 CRM 账号密码实现自动登录，无需手动操作
2. **自动识别微信号**：解析指定组织（如"青甜乡创"）下所有员工微信账号
3. **智能筛选客户**：按"最近沟通时间"范围自动翻页勾选符合条件的客户
4. **精准导出记录**：导出"聊天记录"（而非"好友列表"），自动填写日期范围
5. **智能下载归档**：从内容识别销售人员，按销售名称和日期范围归档文件

## 快速开始

### 交互式运行（推荐新手）

```bash
cd /path/to/skill/scripts
./export_wechat_chats.sh
```

脚本会提示输入：
- CRM 员工微信列表 URL
- 组织名称（如"青甜乡创"）
- 日期范围（上周或自定义）
- 文件保存目录

### 配置文件运行（推荐批量）

创建配置文件 `config.sh`：
```bash
#!/usr/bin/env bash

# 🔐 自动登录配置（可选，推荐）
CRM_LOGIN_URL="https://crm.yunkecn.com/account/login"
CRM_USERNAME="13064171380"
CRM_PASSWORD="147Seaun"

# 工作配置
CRM_WECHAT_LIST_URL="https://crm.yunkecn.com/cms/wechat/wechatlist"
ORG_NAME="青甜乡创"
START_DATE="2026-01-26"
END_DATE="2026-02-01"
TARGET_BASE="/Users/you/Documents/Vault/客户跟进记录"
```

运行：
```bash
./export_wechat_chats.sh config.sh
```

**✨ 自动登录功能**：
- 配置 `CRM_USERNAME` 和 `CRM_PASSWORD` 后，脚本会自动登录 CRM 系统
- 无需手动登录，实现真正的一键导出
- 如果登录失败（如需要验证码），会提示手动登录

## 工作流程

详细的工作流程说明请参考 [workflow.md](references/workflow.md)。

简要步骤：
1. **识别微信号**：解析组织下所有微信账号
2. **筛选客户**：按日期范围逐页筛选客户并勾选
3. **导出记录**：点击"导出聊天记录"并填写日期
4. **等待生成**：等待 90 秒让 CRM 处理导出任务
5. **下载归档**：从下载中心下载文件并按销售名称归档

## 输出格式

文件命名：`YYYYMMDD-YYYYMMDD<销售名>.xlsx`

示例：
- `20260126-20260201黄梦飞.xlsx`
- `20260126-20260201董安妮.xlsx`

目录结构：
```
TARGET_BASE/
├── 黄梦飞/
│   └── 聊天记录原件/
│       └── 20260126-20260201黄梦飞.xlsx
└── 董安妮/
    └── 聊天记录原件/
        └── 20260126-20260201董安妮.xlsx
```

## 关键技术点

### 1. 日期范围处理

**用户指定**：2026-01-26 至 2026-02-01
**实际填写**：开始 2026-01-26，结束 2026-02-02（+1天）

**原因**：CRM 系统按排他性解释结束日期：
- 2026-02-02 00:00（排他）= 2026-02-01 23:59（包含）

### 2. 按钮精确匹配

**错误**：点击"导 出"→ 导出"好友列表"
**正确**：点击"导出聊天记录"→ 导出"聊天记录"

脚本使用精确匹配：
```javascript
role === 'button' && name === '导出聊天记录'
```

### 3. 页面加载检查

进入客户列表后检查是否"暂无数据"：
- 如果异常，等待 5 秒重试（最多 3 次）
- 仍失败则跳过该微信号并记录

### 4. 销售人员识别

从 xlsx 文件内容而非文件名识别：
```bash
unzip -p file.xlsx xl/sharedStrings.xml | grep "黄梦飞\|董安妮\|..." | wc -l
```

统计各销售名称出现次数，选择最高的作为文件归属

## 故障排除

### 问题 1：未找到组织下的微信号

**症状**：提示"未找到 XXX 下的微信号"

**原因**：
- 组织名称不匹配
- 页面未展开组织
- 快照解析失败

**解决**：
1. 检查组织名称拼写（区分大小写）
2. 手动确认页面已展开目标组织
3. 查看 `/tmp/wechat_refs.txt` 是否为空

### 问题 2：某个微信号页面加载失败

**症状**：提示"页面加载失败"或"暂无数据"

**原因**：网络延迟或页面未完全渲染

**解决**：
- 脚本已内置重试逻辑（等待 5 秒，重试 3 次）
- 如持续失败，手动进入该微信号确认页面是否正常
- 检查网络连接

### 问题 3：导出了"好友列表"而非"聊天记录"

**症状**：下载的文件是好友列表 xlsx

**原因**：点击了错误的按钮

**解决**：
- 脚本已修正为精确匹配"导出聊天记录"按钮
- 如仍有问题，检查 CRM 页面结构是否变化
- 查看 `export_single_wechat.sh` 中的按钮识别逻辑

### 问题 4：文件未正确归档

**症状**：文件下载了但未移动到正确目录

**原因**：
- 销售人员名称识别失败
- 目标目录不存在
- 权限问题

**解决**：
1. 检查销售名称列表是否包含该销售
2. 确认 `TARGET_BASE` 目录存在且有写权限
3. 查看 `/tmp/` 下是否有未移动的临时文件

### 问题 5：agent-browser 命令超时

**症状**："Resource temporarily unavailable"

**原因**：agent-browser 偶尔卡死

**解决**：
- 脚本已加入 timeout 和重试逻辑
- 如频繁超时，增加 timeout 时间（当前 40 秒）
- 重启 agent-browser 或重新登录 CRM

## 依赖项

### 必需
- **agent-browser**：网页自动化工具（需已登录 CRM）
- **Node.js**：执行 JavaScript 解析脚本
- **Bash**：Shell 脚本环境

### 可选
- **unzip**：解压 xlsx 文件识别销售人员（macOS 自带）

## 配置选项

### 环境变量

所有脚本都通过环境变量接收配置：

| 变量 | 说明 | 示例 |
|------|------|------|
| `CRM_WECHAT_LIST_URL` | CRM 员工微信列表 URL | `https://crm.yunkecn.com/cms/wechat/wechatlist` |
| `ORG_NAME` | 组织名称关键词 | `青甜乡创` |
| `START_DATE` | 筛选开始日期 | `2026-01-26` |
| `END_DATE` | 筛选结束日期 | `2026-02-01` |
| `TARGET_BASE` | 文件保存根目录 | `/path/to/vault/客户跟进记录` |

### 销售名称列表

编辑 `download_and_archive.sh` 中的销售名称列表：
```bash
sales_names=("黄梦飞" "董安妮" "张三" "李四")
```

添加新销售时，在数组中追加名称即可。

## 性能优化

### 减少等待时间

如果 CRM 处理速度快，可减少等待时间：
```bash
# 从 90 秒减少到 60 秒
sleep 60
```

### 跳过已存在文件

编辑 `download_and_archive.sh`，在文件移动前添加：
```bash
if [ -f "$TARGET_FILE" ]; then
  echo "文件已存在，跳过"
  exit 0
fi
```

### 并行下载（实验性）

**注意**：当前不支持，可能导致文件冲突

## 扩展指南

### 适配其他 CRM

1. 修改 URL 配置
2. 调整组织识别关键词
3. 更新页面元素识别逻辑（ref 名称、role）
4. 修改销售名称列表

### 支持更多导出格式

- **CSV**：修改下载脚本识别 `.csv` 文件
- **HTML**：解析 HTML 聊天记录格式
- **JSON**：处理 JSON 格式的导出数据

## 相关文档

- [详细工作流程](references/workflow.md) - 完整的技术细节和实现原理
- [故障排除指南](references/workflow.md#常见问题排查) - 更多问题的解决方案

## 最佳实践

1. **首次使用**：先用交互式模式熟悉流程
2. **批量导出**：创建配置文件，便于重复执行
3. **定期备份**：每周自动导出上周记录
4. **检查结果**：导出完成后查看汇总报告，确认成功数量
5. **更新销售名称**：新增销售时及时更新名称列表

## 示例用例

### 用例 1：导出上周记录

```bash
# 使用默认日期范围（上周一～上周日）
./export_wechat_chats.sh
# 选择选项 1（上周）
```

### 用例 2：导出特定日期范围

```bash
# 创建配置文件
cat > monthly_export.sh <<EOF
CRM_WECHAT_LIST_URL="https://crm.yunkecn.com/cms/wechat/wechatlist"
ORG_NAME="青甜乡创"
START_DATE="2026-01-01"
END_DATE="2026-01-31"
TARGET_BASE="/path/to/vault/客户跟进记录"
EOF

# 运行导出
./export_wechat_chats.sh monthly_export.sh
```

### 用例 3：定时任务

```bash
# 添加 cron 任务，每周一早上 9 点导出上周记录
0 9 * * 1 cd /path/to/scripts && ./export_wechat_chats.sh /path/to/config.sh
```

## 版本信息

- **Skill 名称**：yunkecrm
- **当前版本**：1.0.0
- **创建日期**：2026-02-03
- **适用 CRM**：云客 CRM (yunkecn.com)
- **测试组织**：青甜乡创
