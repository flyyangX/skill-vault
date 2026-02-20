#!/usr/bin/env bash
# CRM 微信聊天记录批量导出工具
# 功能：自动识别指定组织下所有微信号，按日期范围筛选客户并导出聊天记录
# 用法：./export_wechat_chats.sh [配置文件路径]
#      或交互式运行（无参数时会提示输入必要信息）

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CONFIG_FILE="${1:-}"

# ===== 配置加载 =====
load_config() {
  if [ -n "$CONFIG_FILE" ] && [ -f "$CONFIG_FILE" ]; then
    echo "加载配置文件: $CONFIG_FILE"
    source "$CONFIG_FILE"
  else
    # 交互式配置
    echo "=== CRM 微信聊天记录导出工具 ==="
    echo ""
    
    # CRM URL
    read -p "CRM 员工微信列表 URL [https://crm.yunkecn.com/cms/wechat/wechatlist]: " input_url
    CRM_WECHAT_LIST_URL="${input_url:-https://crm.yunkecn.com/cms/wechat/wechatlist}"
    
    # 组织名称
    read -p "要导出的组织名称（如：青甜乡创）: " ORG_NAME
    : "${ORG_NAME:?组织名称不能为空}"
    
    # 日期范围
    echo ""
    echo "请选择日期范围："
    echo "1) 上周（上周一～上周日）"
    echo "2) 自定义日期范围"
    read -p "请选择 [1/2]: " date_choice
    
    if [ "$date_choice" == "2" ]; then
      read -p "开始日期 (YYYY-MM-DD): " START_DATE
      read -p "结束日期 (YYYY-MM-DD): " END_DATE
    else
      range=$(node -e "
const today = new Date();
const dow = today.getDay();
const daysBack = dow === 0 ? 7 : dow;
const lastSunday = new Date(today);
lastSunday.setDate(lastSunday.getDate() - daysBack);
const lastMonday = new Date(lastSunday);
lastMonday.setDate(lastSunday.getDate() - 6);
const fmt = (d) => d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');
console.log(fmt(lastMonday) + '\t' + fmt(lastSunday));
")
      START_DATE=$(echo "$range" | cut -f1)
      END_DATE=$(echo "$range" | cut -f2)
    fi
    
    # 目标目录
    read -p "导出文件保存目录 [./exports]: " input_dir
    TARGET_BASE="${input_dir:-./exports}"
  fi
  
  echo ""
  echo "配置信息："
  echo "  CRM URL: $CRM_WECHAT_LIST_URL"
  echo "  组织: $ORG_NAME"
  echo "  日期范围: $START_DATE ~ $END_DATE"
  echo "  保存目录: $TARGET_BASE"
  echo ""
  read -p "确认继续？(Y/n) " confirm
  [[ "$confirm" =~ ^[Nn]$ ]] && exit 0
}

# ===== 辅助函数 =====
retry_command() {
  local max_retry=3
  local delay=2
  local cmd="$*"
  
  for i in $(seq 1 $max_retry); do
    if eval timeout 40 "$cmd" 2>/dev/null; then
      return 0
    fi
    [ $i -lt $max_retry ] && echo "命令失败，$delay 秒后重试 ($i/$max_retry)..." && sleep $delay
  done
  return 1
}

check_page_loaded() {
  local max_check=3
  for i in $(seq 1 $max_check); do
    if agent-browser snapshot -c 2>/dev/null | grep -q "暂无数据"; then
      echo "页面加载异常（暂无数据），等待 5 秒..."
      sleep 5
    else
      return 0
    fi
  done
  echo "⚠️  页面持续显示异常"
  return 1
}

# ===== 主流程 =====
load_config

export START_DATE END_DATE TARGET_BASE ORG_NAME

# 执行自动登录（如果配置了登录凭据）
if [ -n "${CRM_USERNAME:-}" ] && [ -n "${CRM_PASSWORD:-}" ]; then
  echo ""
  echo "🔐 检测到登录凭据，尝试自动登录..."
  export CRM_LOGIN_URL CRM_USERNAME CRM_PASSWORD
  
  if bash "$SCRIPT_DIR/auto_login.sh"; then
    echo "✅ 自动登录成功"
  else
    echo "⚠️  自动登录失败，可能需要手动登录或验证码"
    echo "按回车继续（请确保已在浏览器中手动登录）..."
    read -r
  fi
  sleep 2
else
  echo ""
  echo "⚠️  未配置自动登录凭据，请确保已在浏览器中登录 CRM 系统"
  echo "提示：可在配置文件中设置 CRM_USERNAME 和 CRM_PASSWORD 实现自动登录"
  read -p "按回车继续..." _
fi

echo ""
echo "打开员工微信列表: $CRM_WECHAT_LIST_URL"
retry_command agent-browser open "$CRM_WECHAT_LIST_URL" || { echo "无法打开页面"; exit 1; }
sleep 2

# 展开组织
snap=$(agent-browser snapshot -i --json 2>/dev/null) || true
if echo "$snap" | grep -q '"success":true'; then
  org_ref=$(echo "$snap" | node -e "
let d=''; process.stdin.on('data',c=>d+=c);
process.stdin.on('end',()=>{
  try {
    const j=JSON.parse(d);
    if(!j.success||!j.data||!j.data.refs) return;
    for(const[id,o] of Object.entries(j.data.refs)){
      if(o&&o.name&&String(o.name).includes('$ORG_NAME')){ console.log(id); return; }
    }
  }catch(e){}
});
" 2>/dev/null) || true
  if [ -n "$org_ref" ]; then
    retry_command agent-browser click @$org_ref && echo "✓ 已展开 $ORG_NAME" && sleep 1
  fi
fi

# 解析微信号
agent-browser snapshot -c --json 2>/dev/null | node "$SCRIPT_DIR/parse_wechat_list.js" "$ORG_NAME" > /tmp/wechat_refs.txt || true
ref_list=()
while IFS= read -r r; do [ -n "$r" ] && ref_list+=("$r"); done < /tmp/wechat_refs.txt

if [ ${#ref_list[@]} -eq 0 ]; then
  echo "未找到 $ORG_NAME 下的微信号"
  exit 1
fi

echo "$ORG_NAME 下共 ${#ref_list[@]} 个微信号"

# 导出每个微信号
failed_accounts=()
success_count=0

for idx in $(seq 1 ${#ref_list[@]}); do
  echo ""
  echo "======== 处理第 $idx/${#ref_list[@]} 个微信号 ========"
  
  agent-browser snapshot -c --json 2>/dev/null | node "$SCRIPT_DIR/parse_wechat_list.js" "$ORG_NAME" > /tmp/wechat_refs_current.txt || true
  current_refs=()
  while IFS= read -r r; do [ -n "$r" ] && current_refs+=("$r"); done < /tmp/wechat_refs_current.txt
  ref="${current_refs[$((idx-1))]}"
  
  if [ -z "$ref" ]; then
    echo "⚠️  未找到第 $idx 个微信号的引用"
    failed_accounts+=("第 $idx 个微信号（未找到引用）")
    continue
  fi
  
  if ! retry_command agent-browser click @$ref; then
    echo "⚠️  点击第 $idx 个微信号失败"
    failed_accounts+=("第 $idx 个微信号（点击失败）")
    continue
  fi
  
  sleep 3
  
  if ! check_page_loaded; then
    echo "⚠️  第 $idx 个微信号页面加载失败"
    failed_accounts+=("第 $idx 个微信号（页面加载失败）")
    agent-browser open "$CRM_WECHAT_LIST_URL"
    sleep 2
    continue
  fi
  
  if bash "$SCRIPT_DIR/export_single_wechat.sh" "$START_DATE" "$END_DATE"; then
    ((success_count++))
  else
    echo "⚠️  第 $idx 个微信号导出失败"
    failed_accounts+=("第 $idx 个微信号")
  fi
  
  # 返回列表
  agent-browser open "$CRM_WECHAT_LIST_URL"
  sleep 2
  org_ref=$(agent-browser snapshot -i --json 2>/dev/null | node -e "
let d=''; process.stdin.on('data',c=>d+=c);
process.stdin.on('end',()=>{
  try {
    const j=JSON.parse(d);
    if(!j.success||!j.data||!j.data.refs) return;
    for(const[id,o] of Object.entries(j.data.refs)){
      if(o&&o.name&&String(o.name).includes('$ORG_NAME')){ console.log(id); return; }
    }
  }catch(e){}
});
" 2>/dev/null) || true
  [ -n "$org_ref" ] && retry_command agent-browser click @$org_ref && sleep 1
done

echo ""
echo "======== 等待下载中心生成文件（90 秒）========"
sleep 90

echo "======== 开始下载并归档文件 ========"
export EXPORT_START="$START_DATE"
export EXPORT_END="$END_DATE"

for i in $(seq 1 ${#ref_list[@]}); do
  echo "--- 下载并移动文件 $i/${#ref_list[@]} ---"
  bash "$SCRIPT_DIR/download_and_archive.sh" 2>/dev/null || echo "本轮无新文件或失败"
  sleep 2
done

echo ""
echo "======== 导出完成汇总 ========"
echo "成功: $success_count/${#ref_list[@]}"
if [ ${#failed_accounts[@]} -gt 0 ]; then
  echo "失败: ${#failed_accounts[@]}"
  for acc in "${failed_accounts[@]}"; do
    echo "  - $acc"
  done
fi

echo ""
echo "导出文件位置: $TARGET_BASE"
find "$TARGET_BASE" -name "*${START_DATE//-/}*.xlsx" -mmin -120 2>/dev/null | while read -r f; do
  size=$(ls -lh "$f" | awk '{print $5}')
  echo "  ✓ $(basename "$f") ($size)"
done

echo ""
echo "全部完成！"
