# Agent Skills 统一管理

通过 iCloud + symlink 实现多 AI 工具的 skills 统一管理。

## 目录结构

```
agent-skills/
├── README.md       # 本文档
├── setup.sh        # 新电脑配置脚本
└── skills/         # 所有 skills 存放于此
    ├── skill-a/
    │   └── SKILL.md
    ├── skill-b/
    │   └── SKILL.md
    └── ...
```

## 支持的工具

| 工具 | Symlink 路径 |
|------|-------------|
| Claude Code | `~/.claude/skills` |
| Cursor | `~/.cursor/skills` |
| Codex | `~/.codex/skills` |
| OpenCode | `~/.config/opencode/skill` |
| Windsurf | `~/.windsurf/skills` |
| Gemini CLI | `~/.gemini/skills` |

## 新电脑配置

1. 确保 iCloud 已登录并同步完成
2. 运行 setup 脚本：

```bash
cd ~/Library/Mobile\ Documents/com~apple~CloudDocs/agent-skills
./setup.sh
```

## 日常使用

### 添加新 Skill

直接在 `skills/` 目录下创建文件夹：

```bash
cd ~/Library/Mobile\ Documents/com~apple~CloudDocs/agent-skills/skills
mkdir my-new-skill
# 创建 SKILL.md（必需）
```

Skill 目录结构：
```
my-new-skill/
├── SKILL.md        # 必需，skill 描述和指令
├── reference.md    # 可选，参考文档
└── scripts/        # 可选，辅助脚本
```

### 删除 Skill

```bash
rm -rf ~/Library/Mobile\ Documents/com~apple~CloudDocs/agent-skills/skills/skill-name
```

### 查看已安装 Skills

```bash
ls ~/Library/Mobile\ Documents/com~apple~CloudDocs/agent-skills/skills
```

## 工作原理

```
iCloud/agent-skills/skills/  ← 唯一源（iCloud 自动同步）
    ↑
    ├── ~/.claude/skills      → symlink
    ├── ~/.cursor/skills      → symlink
    ├── ~/.codex/skills       → symlink
    ├── ~/.config/opencode/skill → symlink
    ├── ~/.windsurf/skills    → symlink
    └── ~/.gemini/skills      → symlink
```

- **一处修改，全部生效**：改 skills/ 里的任何文件，所有工具立即可用
- **多设备同步**：iCloud 自动同步，换电脑只需跑一次 setup.sh
- **零依赖**：不需要额外工具，纯系统功能

## 添加新工具支持

如果有新的 AI 工具需要支持，编辑 `setup.sh`，添加对应的 symlink 命令：

```bash
# 新工具示例
echo "→ 配置 NewTool..."
mkdir -p "$HOME/.newtool" 2>/dev/null
rm -rf "$HOME/.newtool/skills" 2>/dev/null
ln -sfn "$SKILLS_SRC" "$HOME/.newtool/skills"
echo "  ✓ ~/.newtool/skills"
```

## 注意事项

1. **iCloud 同步延迟**：修改后可能需要几秒到几分钟同步到其他设备
2. **离线编辑**：离线时的修改会在联网后自动同步
3. **冲突处理**：如果多设备同时编辑同一文件，iCloud 会生成副本，需手动合并
4. **不要删除源目录**：删除 `skills/` 目录会导致所有 symlink 失效

## 快捷访问

在 shell 配置中添加别名（可选）：

```bash
# 添加到 ~/.zshrc 或 ~/.bashrc
alias skills='cd ~/Library/Mobile\ Documents/com~apple~CloudDocs/agent-skills/skills'
```

然后直接输入 `skills` 即可跳转到 skills 目录。
