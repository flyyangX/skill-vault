#!/usr/bin/env node
/**
 * 解析员工微信列表，提取指定组织下所有微信号的"好友数"链接 ref
 * 用法: node parse_wechat_list.js <组织名称关键词>
 * 输入: agent-browser snapshot -c --json 的 stdout
 * 输出: 每行一个 ref（如 e54）
 */

const orgName = process.argv[2];
if (!orgName) {
  console.error('Usage: node parse_wechat_list.js <组织名称>');
  process.exit(1);
}

let input = '';
process.stdin.on('data', chunk => input += chunk);
process.stdin.on('end', () => {
  let data;
  try {
    data = JSON.parse(input);
  } catch (e) {
    console.error('JSON parse error:', e.message);
    process.exit(1);
  }

  if (!data.success || !data.data) {
    console.error('Invalid snapshot data');
    process.exit(1);
  }

  const snapshot = data.data.snapshot || '';
  const friendCountRefs = [];

  // 按行分割，识别包含组织名称的 row
  const lines = snapshot.split('\n');
  let currentBlock = [];
  let isTargetRow = false;

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    
    // 遇到新的 row 标记
    if (/^\s*-\s+row\s+"/.test(line)) {
      // 处理前一个 block
      if (currentBlock.length && isTargetRow) {
        const blockText = currentBlock.join('\n');
        // 查找所有数字链接（好友数）
        const linkMatches = blockText.match(/link\s+"(\d+)"\s+\[ref=(e\d+)\]/g);
        if (linkMatches && linkMatches.length) {
          // 选择数字最大的链接（通常是好友数）
          let bestRef = null;
          let bestNum = 0;
          for (const m of linkMatches) {
            const [, num, ref] = m.match(/link\s+"(\d+)"\s+\[ref=(e\d+)\]/);
            const n = parseInt(num, 10);
            if (n > bestNum) {
              bestNum = n;
              bestRef = ref;
            }
          }
          if (bestRef) {
            friendCountRefs.push(bestRef);
          }
        }
      }
      
      // 开始新 block
      currentBlock = [line];
      isTargetRow = line.includes(orgName);
      continue;
    }
    
    // 累积当前 block 的行
    if (currentBlock.length) {
      currentBlock.push(line);
      if (!isTargetRow && line.includes(orgName)) {
        isTargetRow = true;
      }
    }
  }

  // 处理最后一个 block
  if (currentBlock.length && isTargetRow) {
    const blockText = currentBlock.join('\n');
    const linkMatches = blockText.match(/link\s+"(\d+)"\s+\[ref=(e\d+)\]/g);
    if (linkMatches && linkMatches.length) {
      let bestRef = null;
      let bestNum = 0;
      for (const m of linkMatches) {
        const [, num, ref] = m.match(/link\s+"(\d+)"\s+\[ref=(e\d+)\]/);
        const n = parseInt(num, 10);
        if (n > bestNum) {
          bestNum = n;
          bestRef = ref;
        }
      }
      if (bestRef) {
        friendCountRefs.push(bestRef);
      }
    }
  }

  // 去重
  const uniqueRefs = [...new Set(friendCountRefs)];
  uniqueRefs.forEach(ref => console.log(ref));
});
