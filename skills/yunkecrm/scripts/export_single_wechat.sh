#!/usr/bin/env bash
# 使用「尾日页/首日页按行勾选 + 中间页全选」策略，跑完当前微信客户列表，若有勾选则点导出并填日期提交。
# 用法: ./run_wechat_export.sh [开始日期 结束日期]
#       不传参时按「上周一～上周日」；传参示例: ./run_wechat_export.sh 2026-01-26 2026-02-01
# 依赖：agent-browser 已打开到 微信客户 列表页，parse_customer_list.js 同目录。
set -e
VAULT="${VAULT:-$(dirname "$0")}"
cd "$VAULT"
total_checked=0
page=0

# 最近沟通时间范围：用户传入或默认上周一～上周日
if [ -n "$1" ] && [ -n "$2" ]; then
  START_DATE="$1"
  END_DATE="$2"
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
export START="$START_DATE"
export END="$END_DATE"
echo "最近沟通时间范围: $START_DATE ~ $END_DATE"

while true; do
  ((page++))
  agent-browser snapshot -c --json 2>/dev/null > /tmp/snap.json
  out=$(START="$START_DATE" END="$END_DATE" node parse_customer_list.js < /tmp/snap.json)
  mode=$(echo "$out" | grep '^MODE=' | cut -d= -f2)
  select_all_ref=$(echo "$out" | grep '^SELECT_ALL_REF=' | cut -d= -f2)
  right_ref=$(echo "$out" | grep '^RIGHT_REF=' | cut -d= -f2)
  refs_to_check=$(echo "$out" | grep -E '^e[0-9]+$' || true)

  case "$mode" in
    SKIP)
      echo "Page $page: SKIP (all > $END_DATE)"
      [ -n "$right_ref" ] && agent-browser click @$right_ref 2>/dev/null || break
      ;;
    FIRST_BOUNDARY)
      echo "Page $page: FIRST_BOUNDARY (尾日页，勾选 $(( $(echo "$refs_to_check" | wc -l) )) 行)"
      for ref in $refs_to_check; do agent-browser check @$ref 2>/dev/null && total_checked=$((total_checked+1)); done
      [ -n "$right_ref" ] && agent-browser click @$right_ref 2>/dev/null || break
      ;;
    FULL_SELECT)
      echo "Page $page: FULL_SELECT (中间页全选)"
      [ -n "$select_all_ref" ] && agent-browser check @$select_all_ref 2>/dev/null && total_checked=$((total_checked+10))
      [ -n "$right_ref" ] && agent-browser click @$right_ref 2>/dev/null || break
      ;;
    LAST_BOUNDARY)
      echo "Page $page: LAST_BOUNDARY (首日页，勾选 $(( $(echo "$refs_to_check" | wc -l) )) 行)"
      for ref in $refs_to_check; do agent-browser check @$ref 2>/dev/null && total_checked=$((total_checked+1)); done
      echo "Done. Total checked: $total_checked"
      break
      ;;
    DONE)
      echo "Page $page: DONE (已过 $END_DATE)"
      echo "Total checked: $total_checked"
      break
      ;;
    *)
      echo "Page $page: unknown MODE=$mode"
      [ -n "$right_ref" ] && agent-browser click @$right_ref 2>/dev/null || break
      ;;
  esac
  sleep 0.4
done

# 供上层脚本解析
echo "TOTAL_CHECKED=$total_checked"

if [ "$total_checked" -eq 0 ]; then
  echo "未勾选任何客户，跳过导出。"
  exit 0
fi

# 点「导出聊天记录」按钮（精确匹配，避免点到「导 出」导出好友列表）
export_chat_btn=$(agent-browser snapshot -i --json 2>/dev/null | node -e "
let d=''; process.stdin.on('data',c=>d+=c);
process.stdin.on('end',()=>{
  try {
    const j=JSON.parse(d);
    if(!j.success||!j.data||!j.data.refs) return;
    for(const[id,o] of Object.entries(j.data.refs)){
      const n=String(o.name||'').trim();
      if(o.role==='button'&&n==='导出聊天记录'){ console.log(id); return; }
    }
  }catch(e){}
});
" 2>/dev/null) || true

if [ -z "$export_chat_btn" ]; then
  echo "未找到「导出聊天记录」按钮，请在本页手动操作。"
  exit 0
fi

echo "点击「导出聊天记录」按钮（ref=$export_chat_btn）..."
agent-browser click @$export_chat_btn 2>/dev/null || { echo "点击失败"; exit 1; }
sleep 3
agent-browser snapshot -i --json 2>/dev/null > /tmp/export_dlg.json

# 弹窗内按名称找「开始日期」「结束日期」输入框
start_ref=$(node -e "
let d=require('fs').readFileSync('/tmp/export_dlg.json','utf8');
let j=JSON.parse(d);
if(!j.data||!j.data.refs) process.exit(1);
for(const[id,o] of Object.entries(j.data.refs)){
  const n=String(o.name||'');
  if((o.role==='textbox'||o.role==='spinbutton')&&(n.includes('开始')||n.includes('开始日期'))){ console.log(id); break; }
}
" 2>/dev/null) || true
end_ref=$(node -e "
let d=require('fs').readFileSync('/tmp/export_dlg.json','utf8');
let j=JSON.parse(d);
if(!j.data||!j.data.refs) process.exit(1);
for(const[id,o] of Object.entries(j.data.refs)){
  const n=String(o.name||'');
  if((o.role==='textbox'||o.role==='spinbutton')&&(n.includes('结束')||n.includes('结束日期'))){ console.log(id); break; }
}
" 2>/dev/null) || true

if [ -z "$start_ref" ] || [ -z "$end_ref" ]; then
  # 退而求其次：按顺序取前两个日期类输入框
  start_ref=$(node -e "
let d=require('fs').readFileSync('/tmp/export_dlg.json','utf8');
let j=JSON.parse(d);
let c=0;
for(const[id,o] of Object.entries(j.data.refs||{})){
  if(o.role==='textbox'||o.role==='spinbutton'){ c++; if(c===1){ console.log(id); break; } }
}
" 2>/dev/null) || true
  end_ref=$(node -e "
let d=require('fs').readFileSync('/tmp/export_dlg.json','utf8');
let j=JSON.parse(d);
let c=0;
for(const[id,o] of Object.entries(j.data.refs||{})){
  if(o.role==='textbox'||o.role==='spinbutton'){ c++; if(c===2){ console.log(id); break; } }
}
" 2>/dev/null) || true
fi

if [ -z "$start_ref" ] || [ -z "$end_ref" ]; then
  echo "未找到日期输入框（start_ref=$start_ref, end_ref=$end_ref），请检查弹窗结构。"
  agent-browser snapshot -c 2>/dev/null | head -50
  exit 1
fi

# 开始日期：用户指定的日期（如 2026-01-26），即该日 00:00
# 结束日期：用户指定日期 +1 天（如 2026-02-02），以包含指定日期整天（如 2月1日 00:00～23:59）
end_date_plus_one=$(node -e "
const d = new Date('$END_DATE');
d.setDate(d.getDate() + 1);
const fmt = d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0');
console.log(fmt);
")

echo "填写开始日期 $START_DATE (ref=$start_ref) ..."
agent-browser fill @$start_ref "$START_DATE" 2>/dev/null && echo "✓ 已填开始日期"
echo "填写结束日期 $end_date_plus_one (原 $END_DATE +1天，包含该日 23:59，ref=$end_ref) ..."
agent-browser fill @$end_ref "$end_date_plus_one" 2>/dev/null && echo "✓ 已填结束日期"
sleep 1

echo "查找并点击提交按钮（查询/确定/提交，含空格版本）..."
if agent-browser find role button click --name "确 定" 2>/dev/null; then
  echo "✓ 已点击「确 定」"
elif agent-browser find role button click --name "确定" 2>/dev/null; then
  echo "✓ 已点击「确定」"
elif agent-browser find role button click --name "查 询" 2>/dev/null; then
  echo "✓ 已点击「查 询」"
elif agent-browser find role button click --name "查询" 2>/dev/null; then
  echo "✓ 已点击「查询」"
elif agent-browser find role button click --name "提交" 2>/dev/null; then
  echo "✓ 已点击「提交」"
else
  echo "未找到提交按钮，尝试按 ref 点击..."
  btn_ref=$(agent-browser snapshot -i --json 2>/dev/null | node -e "
let d=''; process.stdin.on('data',c=>d+=c);
process.stdin.on('end',()=>{
  const j=JSON.parse(d);
  for(const[id,o] of Object.entries(j.data.refs||{})){
    const n=String(o.name||'');
    if(o.role==='button'&&(n.includes('确定')||n.includes('提交')||n.includes('查询'))){ console.log(id); break; }
  }
});
" 2>/dev/null) || true
  if [ -n "$btn_ref" ]; then
    agent-browser click @$btn_ref 2>/dev/null && echo "✓ 已点击提交按钮 (ref=$btn_ref)"
  else
    echo "未找到提交按钮，导出可能未完成。当前快照："
    agent-browser snapshot -c 2>/dev/null | head -50
    exit 1
  fi
fi

sleep 2
agent-browser snapshot -c 2>/dev/null | head -30 > /tmp/after_submit.txt
if grep -q "成功\|已提交\|任务" /tmp/after_submit.txt 2>/dev/null; then
  echo "✓ 导出已成功提交。开始: $START_DATE 00:00，结束: $END_DATE 23:59 (填写 $end_date_plus_one)。"
else
  echo "导出提交后未见成功提示，请检查。快照前 30 行："
  cat /tmp/after_submit.txt
fi
