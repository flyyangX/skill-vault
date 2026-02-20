#!/bin/bash
# Agent Skills 统一管理 - Setup 脚本
# 在新电脑上运行此脚本，自动配置所有 AI 工具的 skills 目录
#
# 使用方法:
#   cd ~/Library/Mobile\ Documents/com~apple~CloudDocs/agent-skills
#   chmod +x setup.sh
#   ./setup.sh

set -e

SKILLS_SRC="$HOME/Library/Mobile Documents/com~apple~CloudDocs/agent-skills/skills"

echo "🔧 Agent Skills 统一管理 - Setup"
echo "================================"
echo ""
echo "Skills 源目录: $SKILLS_SRC"
echo ""

# 检查源目录是否存在
if [ ! -d "$SKILLS_SRC" ]; then
    echo "❌ 错误: Skills 源目录不存在，请确保 iCloud 已同步"
    exit 1
fi

# 统计 skills 数量
SKILL_COUNT=$(ls -1 "$SKILLS_SRC" 2>/dev/null | grep -v "^\." | wc -l | tr -d ' ')
echo "📦 发现 $SKILL_COUNT 个 skills"
echo ""

# Claude Code
echo "→ 配置 Claude Code..."
mkdir -p "$HOME/.claude" 2>/dev/null
rm -rf "$HOME/.claude/skills" 2>/dev/null
ln -sfn "$SKILLS_SRC" "$HOME/.claude/skills"
echo "  ✓ ~/.claude/skills"

# Cursor
echo "→ 配置 Cursor..."
mkdir -p "$HOME/.cursor" 2>/dev/null
rm -rf "$HOME/.cursor/skills" 2>/dev/null
ln -sfn "$SKILLS_SRC" "$HOME/.cursor/skills"
echo "  ✓ ~/.cursor/skills"

# Codex
echo "→ 配置 Codex..."
mkdir -p "$HOME/.codex" 2>/dev/null
rm -rf "$HOME/.codex/skills" 2>/dev/null
ln -sfn "$SKILLS_SRC" "$HOME/.codex/skills"
echo "  ✓ ~/.codex/skills"

# OpenCode
echo "→ 配置 OpenCode..."
mkdir -p "$HOME/.config/opencode" 2>/dev/null
rm -rf "$HOME/.config/opencode/skill" 2>/dev/null
ln -sfn "$SKILLS_SRC" "$HOME/.config/opencode/skill"
echo "  ✓ ~/.config/opencode/skill"

# Windsurf (如果需要)
echo "→ 配置 Windsurf..."
mkdir -p "$HOME/.windsurf" 2>/dev/null
rm -rf "$HOME/.windsurf/skills" 2>/dev/null
ln -sfn "$SKILLS_SRC" "$HOME/.windsurf/skills"
echo "  ✓ ~/.windsurf/skills"

# Gemini CLI (如果需要)
echo "→ 配置 Gemini CLI..."
mkdir -p "$HOME/.gemini" 2>/dev/null
rm -rf "$HOME/.gemini/skills" 2>/dev/null
ln -sfn "$SKILLS_SRC" "$HOME/.gemini/skills"
echo "  ✓ ~/.gemini/skills"

echo ""
echo "================================"
echo "✅ 配置完成！"
echo ""
echo "所有工具现在共享同一份 skills:"
echo "  $SKILLS_SRC"
echo ""
echo "添加/修改 skill 后，所有工具立即生效。"
