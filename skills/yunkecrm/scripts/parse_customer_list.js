#!/usr/bin/env node
/**
 * 解析 agent-browser snapshot --json，按「上周首尾日 + 中间全选」策略输出。
 * 假定：列表按 最近沟通时间 倒序（新在前）。
 * 策略：
 *   - 尾日页：第一个出现 <= 上周日 的页，只勾选在 [START,END] 的行
 *   - 中间页：整页日期都在 [START,END]，全选
 *   - 首日页：出现 上周一 的页，只勾选在 [START,END] 的行，之后结束
 * 输出（stdout）：
 *   MODE=<SKIP|FIRST_BOUNDARY|FULL_SELECT|LAST_BOUNDARY|DONE>
 *   [每行一个要勾选的行复选框 ref，仅当 MODE 为 FIRST_BOUNDARY/LAST_BOUNDARY]
 *   SELECT_ALL_REF=<ref>
 *   RIGHT_REF=<ref>
 */
const fs = require('fs');
const input = fs.readFileSync(0, 'utf8');
let data;
try {
  data = JSON.parse(input);
} catch (e) {
  process.exit(1);
}
if (!data.success || !data.data) process.exit(1);

const refs = data.data.refs;
const snapshot = data.data.snapshot || '';

// 最近沟通时间范围：优先用用户提供的环境变量 START/END，否则按本地日期算上周一～上周日
let START = process.env.START;
let END = process.env.END;
if (!START || !END) {
  const today = new Date();
  const dow = today.getDay();
  const daysBack = dow === 0 ? 7 : dow;
  const lastSunday = new Date(today);
  lastSunday.setDate(lastSunday.getDate() - daysBack);
  const lastMonday = new Date(lastSunday);
  lastMonday.setDate(lastSunday.getDate() - 6);
  const fmt = (d) => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  START = START || fmt(lastMonday);
  END = END || fmt(lastSunday);
}

// 表头「全选」复选框 ref
let selectAllRef = null;
for (const [id, o] of Object.entries(refs)) {
  if (o.role === 'checkbox' && o.name === 'Select all') {
    selectAllRef = id;
    break;
  }
}

// 下一页按钮 ref
let rightRef = null;
for (const [id, o] of Object.entries(refs)) {
  if (o.role === 'button' && (o.name === 'right' || o.name === '下一页')) {
    rightRef = id;
    break;
  }
}

const rowBlocks = snapshot.split(/\n\s+- row "/);
const rows = []; // { checkboxRef, date }

for (let i = 1; i < rowBlocks.length; i++) {
  const block = rowBlocks[i];
  const cbMatch = block.match(/checkbox\s+\[ref=(e\d+)\]/);
  const dateMatch = block.match(/cell\s+"(2026-\d{2}-\d{2})[\s\d:]*"/);
  if (!cbMatch) continue;
  const date = dateMatch ? dateMatch[1] : null;
  rows.push({ checkboxRef: cbMatch[1], date });
}

const inRange = (d) => d && d >= START && d <= END;
const gtEnd = (d) => d && d > END;
const ltStart = (d) => d && d < START;

const dates = rows.map((r) => r.date).filter(Boolean);
const allInRange = dates.length > 0 && dates.every((d) => inRange(d));
const allGtEnd = dates.length > 0 && dates.every((d) => gtEnd(d));
const allLtStart = dates.length > 0 && dates.every((d) => ltStart(d));
const hasInRange = dates.some((d) => inRange(d));
const hasGtEnd = dates.some((d) => gtEnd(d));
const hasLtStart = dates.some((d) => ltStart(d));

let mode;
if (allGtEnd) {
  mode = 'SKIP';
} else if (hasInRange && hasGtEnd && !hasLtStart) {
  mode = 'FIRST_BOUNDARY';
} else if (allInRange) {
  mode = 'FULL_SELECT';
} else if (hasInRange && hasLtStart) {
  mode = 'LAST_BOUNDARY';
} else if (allLtStart) {
  mode = 'DONE';
} else if (hasInRange) {
  mode = 'FIRST_BOUNDARY';
} else {
  mode = 'SKIP';
}

console.log('MODE=' + mode);

if (mode === 'FIRST_BOUNDARY' || mode === 'LAST_BOUNDARY') {
  rows.forEach((r) => {
    if (inRange(r.date)) console.log(r.checkboxRef);
  });
}

console.log('SELECT_ALL_REF=' + (selectAllRef || ''));
console.log('RIGHT_REF=' + (rightRef || ''));
