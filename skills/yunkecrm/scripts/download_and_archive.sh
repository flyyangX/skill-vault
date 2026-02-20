#!/usr/bin/env bash
# 从云客下载中心下载刚导出的聊天记录，校验后移动到对应销售客服的「聊天记录原件」目录。
# 流程: 打开下载中心 → 点击下载（保存到临时目录）→ 从文件内容识别客服 → 直接移入 Vault 对应 聊天记录原件/
#       不经过本机 ~/Downloads，仅在 download 失败时 fallback 为点击后等待 ~/Downloads 内新文件。
# 用法: ./download_and_move.sh [销售客服文件夹名]
#       不传参时根据下载中心页面或下载文件内部内容自动识别（与 03-客户跟进记录 下已有子目录名匹配）。
# 依赖: agent-browser 已登录 CRM；导出任务已提交并可在下载中心看到。
set -e
VAULT="${VAULT:-$(cd "$(dirname "$0")" && pwd)}"
DOWNLOADS="/Users/xiayanghui/Downloads"
TARGET_BASE="$VAULT/共享仓库/02-青甜乡创学院｜乡创培训/03-成交端｜销售转化体系/03-客户跟进记录"
DOWNLOAD_CENTER_URL="https://crm.yunkecn.com/cms/dowload"

# 根据实际目录结构识别「销售客服」候选：03-客户跟进记录 下存在 聊天记录原件 的子目录名
SALES_FOLDERS=()
for d in "$TARGET_BASE"/*/; do
  [ -d "${d}聊天记录原件" ] && SALES_FOLDERS+=("$(basename "$d")")
done
if [ ${#SALES_FOLDERS[@]} -eq 0 ]; then
  echo "未找到目标目录：$TARGET_BASE/*/聊天记录原件"
  exit 1
fi

# 可选参数：若传入则必须是已存在的销售客服文件夹名
SALES_PERSON=""
if [ -n "$1" ]; then
  for f in "${SALES_FOLDERS[@]}"; do
    if [ "$f" = "$1" ]; then SALES_PERSON="$1"; break; fi
  done
  if [ -z "$SALES_PERSON" ]; then
    echo "未找到销售客服目录: $1（当前可选: ${SALES_FOLDERS[*]}）"
    exit 1
  fi
  echo "使用参数指定销售客服: $SALES_PERSON"
fi

echo "打开下载中心: $DOWNLOAD_CENTER_URL"
agent-browser open "$DOWNLOAD_CENTER_URL"
sleep 3

echo "获取页面快照，尝试从页面文字识别销售客服..."
snap=$(agent-browser snapshot -i --json 2>/dev/null) || true
dl_ref=""
if echo "$snap" | grep -q '"success":true'; then
  # 从快照中：1) 找第一个「下载」按钮 ref；2) 收集页面中所有 ref 的 name 拼接成文本，用于匹配销售客服名
  result=$(echo "$snap" | node -e "
let d='';
process.stdin.on('data',c=>d+=c);
process.stdin.on('end',()=>{
  try {
    const j=JSON.parse(d);
    if(!j.success||!j.data||!j.data.refs) return;
    let dlRef='';
    const names=[];
    for(const[id,o] of Object.entries(j.data.refs)){
      if(o&&o.name){
        const n=String(o.name).trim();
        names.push(n);
        if(!dlRef&&(n.includes('下载')||n.toLowerCase().includes('download'))) dlRef=id;
      }
    }
    const pageText=names.join(' ');
    console.log(JSON.stringify({ dlRef, pageText }));
  }catch(e){}
});
" 2>/dev/null) || true
  if [ -n "$result" ]; then
    dl_ref=$(echo "$result" | node -e "let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{const j=JSON.parse(d);if(j.dlRef)process.stdout.write(j.dlRef);});")
    if [ -z "$SALES_PERSON" ] && [ -n "$result" ]; then
      page_text=$(echo "$result" | node -e "let d='';process.stdin.on('data',c=>d+=c);process.stdin.on('end',()=>{const j=JSON.parse(d);if(j.pageText)process.stdout.write(j.pageText);});")
      for f in "${SALES_FOLDERS[@]}"; do
        if echo "$page_text" | grep -qF "$f"; then
          SALES_PERSON="$f"
          echo "从页面文字识别到销售客服: $SALES_PERSON"
          break
        fi
      done
    fi
  fi
fi

# 使用 agent-browser download 直接保存到临时目录，识别后移入 Vault，不经过本机下载目录
DOWNLOAD_FILE="${TMPDIR:-/tmp}/crm_export_$$.xlsx"
if [ -n "$dl_ref" ]; then
  echo "使用 download 命令点击并保存到临时文件，识别后直接移入 Vault"
  if agent-browser download @$dl_ref "$DOWNLOAD_FILE" 2>/dev/null && [ -f "$DOWNLOAD_FILE" ]; then
    latest="$DOWNLOAD_FILE"
    echo "已保存到临时文件: $latest"
  else
    echo "download 命令未得到文件（可能点到了表头或任务未就绪），改为仅点击并等待 ~/Downloads 内新文件..."
    agent-browser click @$dl_ref 2>/dev/null && true
    latest=""
    new=""
    for i in $(seq 1 45); do
      sleep 2
      new=$(find "$DOWNLOADS" -maxdepth 1 -type f \( -name '*.xlsx' -o -name '*.zip' -o -name '*.xls' \) -mmin -3 2>/dev/null | head -1)
      if [ -n "$new" ]; then
        echo "发现新文件: $new"
        latest="$new"
        break
      fi
    done
    if [ -z "$latest" ]; then
      echo "超时：约 1.5 分钟内未发现新 xlsx/zip。请确认：1) 下载中心任务已可下载 2) 点的是具体某一行的「下载」"
      exit 1
    fi
  fi
else
  echo "未在页面找到「下载」按钮，请在此页手动点击下载。"
  echo "下载完成后可再次运行本脚本（不传参），将根据文件内容识别并移动到对应 聊天记录原件 目录。"
  exit 0
fi

if [ -z "$latest" ]; then
  echo "未获取到下载文件。"
  exit 1
fi

# 若尚未识别销售客服，从下载文件内容中识别（xlsx 为 zip，解压出 XML 文本后匹配子目录名）
if [ -z "$SALES_PERSON" ]; then
  echo "从文件内容识别销售客服..."
  file_content=""
  ext_lower="${latest##*.}"
  case "${ext_lower}" in
    xlsx)
      # xlsx 为 zip，解压输出到 stdout，过滤二进制/空字节后搜索
      file_content=$(unzip -c "$latest" 2>/dev/null | tr -d '\0' | head -c 500000) || true
      ;;
    zip)
      # 可能是打包的 xlsx，解压后搜 zip 内文本
      file_content=$(unzip -c "$latest" 2>/dev/null | tr -d '\0' | head -c 500000) || true
      ;;
    *)
      # xls 等：用 strings 提取可读文本
      file_content=$(strings "$latest" 2>/dev/null | head -c 500000) || true
      ;;
  esac
  if [ -n "$file_content" ]; then
    best_folder=""
    best_count=0
    for f in "${SALES_FOLDERS[@]}"; do
      count=$(echo "$file_content" | grep -oF "$f" | wc -l | tr -d ' ')
      [ -z "$count" ] && count=0
      if [ "$count" -gt "$best_count" ]; then
        best_count=$count
        best_folder="$f"
      fi
    done
    if [ -n "$best_folder" ] && [ "$best_count" -gt 0 ]; then
      SALES_PERSON="$best_folder"
      echo "从文件内容识别到销售客服: $SALES_PERSON（出现 $best_count 次）"
    fi
  fi
fi
if [ -z "$SALES_PERSON" ]; then
  if [ ${#SALES_FOLDERS[@]} -eq 1 ]; then
    SALES_PERSON="${SALES_FOLDERS[0]}"
    echo "仅存在一名销售客服目录，使用: $SALES_PERSON"
  else
    echo "无法从页面或文件内容识别销售客服。当前可选目录: ${SALES_FOLDERS[*]}"
    echo "请手动将文件移动到对应 聊天记录原件，或运行: $0 <目录名>"
    exit 1
  fi
fi

TARGET_DIR="$TARGET_BASE/$SALES_PERSON/聊天记录原件"
mkdir -p "$TARGET_DIR"

# 文件名：那一周的日期范围 + 销售名，格式 20260126-20260201黄梦飞.xlsx
# 优先用用户提供的 EXPORT_START/EXPORT_END（与筛选「最近沟通时间」一致），否则按上周一～上周日
if [ -n "$EXPORT_START" ] && [ -n "$EXPORT_END" ]; then
  week_start=$(echo "$EXPORT_START" | tr -d '-')
  week_end=$(echo "$EXPORT_END" | tr -d '-')
else
  export_range=$(node -e "
const today = new Date();
const dow = today.getDay();
const daysBack = dow === 0 ? 7 : dow;
const lastSunday = new Date(today);
lastSunday.setDate(lastSunday.getDate() - daysBack);
const lastMonday = new Date(lastSunday);
lastMonday.setDate(lastSunday.getDate() - 6);
const fmt = (dt) => dt.getFullYear() + String(dt.getMonth()+1).padStart(2,'0') + String(dt.getDate()).padStart(2,'0');
console.log(fmt(lastMonday) + '\t' + fmt(lastSunday));
")
  week_start=$(echo "$export_range" | cut -f1 | tr -d '-')
  week_end=$(echo "$export_range" | cut -f2 | tr -d '-')
fi
SAFE_NAME="${week_start}-${week_end}${SALES_PERSON}"

# 校验：文件大小至少 1KB，并列出文件信息供确认
size=$(stat -f%z "$latest" 2>/dev/null || stat -c%s "$latest" 2>/dev/null)
if [ -z "$size" ] || [ "$size" -lt 1000 ]; then
  echo "校验未通过：文件过小或不可读，请检查: $latest"
  exit 1
fi
echo "--- 下载文件确认 ---"
ls -la "$latest"
echo "校验通过: $latest ($size bytes)，将移动至: $TARGET_DIR"

ext="${latest##*.}"
dest="$TARGET_DIR/${SAFE_NAME}.${ext}"
if [ -f "$dest" ]; then
  echo "目标已存在，覆盖: $dest"
fi
mv "$latest" "$dest"
echo "已移动到: $dest"
