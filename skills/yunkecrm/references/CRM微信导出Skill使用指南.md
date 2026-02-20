# 云客 CRM 微信聊天记录导出 Skill 使用指南

## 📦 Skill 信息

- **名称**：`yunkecrm`
- **版本**：1.0.0
- **文件**：`yunkecrm.skill` (21KB)
- **位置**：`Vaults/.cursor/skills/yunkecrm/`

## ✨ 核心功能

这个 skill 实现了从 CRM 系统批量导出微信聊天记录的完整自动化流程：

1. ✅ **自动识别微信号**：解析指定组织（如"青甜乡创"）下所有员工微信账号
2. ✅ **智能筛选客户**：按"最近沟通时间"范围自动翻页勾选符合条件的客户
3. ✅ **精准导出记录**：导出"聊天记录"（而非"好友列表"），自动填写日期范围
4. ✅ **智能下载归档**：从内容识别销售人员，按销售名称和日期范围归档文件
5. ✅ **容错机制**：页面加载检查、命令超时重试、失败账号追踪
6. ✅ **结果汇总**：完成后显示成功/失败数量和文件列表

## 🚀 快速开始

### 方式 1：使用快捷启动脚本（最简单）

```bash
cd "/Users/xiayanghui/Library/Mobile Documents/iCloud~md~obsidian/Documents/Vaults"

# 交互式运行
./导出云客CRM微信记录.sh

# 或使用配置文件
./导出云客CRM微信记录.sh ~/qingtian_weekly.sh
```

### 方式 2：交互式运行（直接调用）

```bash
cd "/Users/xiayanghui/Library/Mobile Documents/iCloud~md~obsidian/Documents/Vaults/.cursor/skills/yunkecrm/scripts"
./export_wechat_chats.sh
```

脚本会提示你输入：
- CRM 员工微信列表 URL（默认：`https://crm.yunkecn.com/cms/wechat/wechatlist`）
- 组织名称（如：`青甜乡创`）
- 日期范围（选择"上周"或自定义）
- 文件保存目录（默认：`./exports`）

### 方式 3：配置文件运行（推荐批量）

1. **创建配置文件** `qingtian_weekly.sh`：

```bash
#!/usr/bin/env bash
CRM_WECHAT_LIST_URL="https://crm.yunkecn.com/cms/wechat/wechatlist"
ORG_NAME="青甜乡创"
START_DATE="2026-01-26"
END_DATE="2026-02-01"
TARGET_BASE="/Users/xiayanghui/Library/Mobile Documents/iCloud~md~obsidian/Documents/Vaults/共享仓库/02-青甜乡创学院｜乡创培训/03-成交端｜销售转化体系/03-客户跟进记录"
```

2. **运行导出**：

```bash
cd "/Users/xiayanghui/Library/Mobile Documents/iCloud~md~obsidian/Documents/Vaults/.cursor/skills/yunkecrm/scripts"
./export_wechat_chats.sh ~/qingtian_weekly.sh
```

## 📁 输出格式

文件命名：`YYYYMMDD-YYYYMMDD<销售名>.xlsx`

示例：
```
共享仓库/02-青甜乡创学院｜乡创培训/03-成交端｜销售转化体系/03-客户跟进记录/
├── 黄梦飞/
│   └── 聊天记录原件/
│       └── 20260126-20260201黄梦飞.xlsx (35KB)
└── 董安妮/
    └── 聊天记录原件/
        └── 20260126-20260201董安妮.xlsx (62KB)
```

## 🔧 关键优化

相比之前的脚本版本，这个 skill 增加了：

### 1. 页面加载稳定性
- 进入客户列表后自动检查是否"暂无数据"
- 异常时等待 5 秒重试（最多 3 次）
- 避免第一次加载失败导致整个导出中断

### 2. 命令超时处理
- 所有 `agent-browser` 命令加入 `timeout 40` 限制
- 失败后自动重试（最多 3 次）
- 减少"Resource temporarily unavailable"错误

### 3. 失败追踪与汇总
- 记录每个失败的微信号及原因
- 导出完成后显示详细汇总：
  ```
  ======== 导出完成汇总 ========
  成功: 2/2
  
  导出文件位置: /path/to/vault/客户跟进记录
    ✓ 20260126-20260201黄梦飞.xlsx (35KB)
    ✓ 20260126-20260201董安妮.xlsx (62KB)
  ```

### 4. 交互式配置
- 无参数运行时提供友好的交互式界面
- 自动计算"上周"日期范围
- 配置确认避免误操作

### 5. 通用性增强
- 不再硬编码"青甜乡创"，支持任意组织
- 可配置的 CRM URL 和目标目录
- 便于适配其他 CRM 系统或项目

## ⚠️ 注意事项

1. **首次使用前**：确保 `agent-browser` 已登录 CRM 系统
2. **日期范围**：脚本会自动将结束日期 +1 天以包含整天（如 2月1日 → 填写 2月2日）
3. **销售名称**：需要在 `download_and_archive.sh` 中维护销售名称列表
4. **执行时间**：完整导出约需 2-3 分钟（取决于微信号数量和客户数量）

## 🔍 故障排除

### 问题 1：未找到组织下的微信号
- 检查组织名称拼写（区分大小写）
- 确认页面已展开目标组织
- 查看 `/tmp/wechat_refs.txt` 内容

### 问题 2：页面加载失败
- 脚本已内置重试逻辑
- 检查网络连接
- 手动进入该微信号确认页面是否正常

### 问题 3：文件未正确归档
- 检查销售名称列表是否包含该销售
- 确认 `TARGET_BASE` 目录存在且有写权限
- 查看 `/tmp/` 下是否有未移动的临时文件

## 📚 完整文档

详细的技术文档和故障排除指南，请查看 skill 内的文档：

```bash
# Skill 路径（可以创建别名方便访问）
YUNKECRM_SKILL="/Users/xiayanghui/Library/Mobile Documents/iCloud~md~obsidian/Documents/Vaults/.cursor/skills/yunkecrm"

# 查看主文档
cat "$YUNKECRM_SKILL/SKILL.md"

# 查看详细工作流程
cat "$YUNKECRM_SKILL/references/workflow.md"
```

或解压 `yunkecrm.skill` 文件查看。

## 🎯 最佳实践

1. **首次使用**：用交互式模式熟悉流程
2. **批量导出**：创建配置文件，便于重复执行
3. **定期备份**：每周自动导出上周记录
4. **检查结果**：导出完成后查看汇总报告
5. **更新销售名称**：新增销售时及时更新名称列表

## 🔄 定时任务示例

添加到 cron，每周一早上 9 点自动导出上周记录：

```bash
# 编辑 crontab
crontab -e

# 添加以下行
0 9 * * 1 cd "/Users/xiayanghui/Library/Mobile Documents/iCloud~md~obsidian/Documents/Vaults/.cursor/skills/yunkecrm/scripts" && ./export_wechat_chats.sh ~/qingtian_weekly.sh >> ~/exports.log 2>&1
```

## 📞 技术支持

如遇到问题：
1. 查看 `/tmp/` 目录下的日志文件
2. 检查 skill 内的 `references/workflow.md` 故障排除部分
3. 或向 AI 助手描述具体错误信息

---

## 📝 更新记录

### v1.0.0 (2026-02-03)
- ✅ 重命名为 `yunkecrm`（云客 CRM 专用）
- ✅ 迁移到 Vault 的 `.cursor/skills` 目录
- ✅ 添加快捷启动脚本 `导出云客CRM微信记录.sh`
- ✅ 完善文档和故障排除指南
- ✅ 增加容错机制和结果汇总

---

**Skill 名称**：yunkecrm
**创建日期**：2026-02-03
**版本**：1.0.0
**适用系统**：云客 CRM (yunkecn.com)
**测试项目**：青甜乡创（可扩展至其他项目）
