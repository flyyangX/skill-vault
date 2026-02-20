#!/usr/bin/env bash
# CRM 微信聊天记录导出配置示例
# 复制此文件为 config.sh 并修改为你的实际配置

# ========================================
# 登录配置
# ========================================
# CRM 登录页面 URL
CRM_LOGIN_URL="https://crm.yunkecn.com/account/login"

# 登录凭据（用于自动登录）
CRM_USERNAME="13064171380"
CRM_PASSWORD="147Seaun"

# ========================================
# 工作页面配置
# ========================================
# CRM 员工微信列表页面 URL
CRM_WECHAT_LIST_URL="https://crm.yunkecn.com/cms/wechat/wechatlist"

# 要导出的组织名称（用于识别微信号）
# 提示：这个名称会在员工列表中匹配
ORG_NAME="青甜乡创"

# 筛选客户的日期范围
# 格式：YYYY-MM-DD
START_DATE="2026-01-26"
END_DATE="2026-02-01"

# 导出文件保存的根目录
# 文件会保存到：TARGET_BASE/<销售名>/聊天记录原件/
# 示例：/Users/you/Documents/Vault/共享仓库/02-青甜乡创学院｜乡创培训/03-成交端｜销售转化体系/03-客户跟进记录
TARGET_BASE="./exports"
