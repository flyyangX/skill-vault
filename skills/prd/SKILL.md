---
name: prd
description: Create and manage Product Requirements Documents (PRDs). Use when: (1) Creating structured task lists with user stories, (2) Specifying features with acceptance criteria, (3) Planning feature implementation for AI agents or human developers.
---

# PRD Skill

Create and manage Product Requirements Documents (PRDs) for feature planning.

## What is a PRD?

A **PRD (Product Requirements Document)** is a structured specification that:

1. Breaks a feature into **small, independent user stories**
2. Defines **verifiable acceptance criteria** for each story
3. Orders tasks by **dependency** (schema → backend → UI)

## Quick Start

1. 在项目中创建/编辑 PRD JSON（**默认路径**：`agents/prd.json`）
2. 为每个 user story 写清楚「可验证」的验收标准（acceptance criteria）
3. 完成一个 story 后，把该 story 的 `passes: false` 更新为 `true`（并在 `notes` 里记录验证方式/命令）

> 备注：`agents/prd.json` 只是默认约定；如果你的项目有不同规范，可以改成任意路径，但请确保团队/Agent 执行脚本也一致使用同一路径。
> 如果 `agents/` 目录不存在，请先创建目录再保存文件。

## prd.json Format

```json
{
  "project": "MyApp",
  "branchName": "feature/feature-name",
  "description": "Short description of the feature",
  "userStories": [
    {
      "id": "US-001",
      "title": "Add priority field to database",
      "description": "As a developer, I need to store task priority.",
      "acceptanceCriteria": [
        "Add priority column: 'high' | 'medium' | 'low'",
        "Generate and run migration",
        "Quality checks pass (typecheck/lint/tests as applicable)"
      ],
      "priority": 1,
      "passes": false,
      "notes": ""
    }
  ]
}
```

### Field Descriptions

| Field | Description |
|-------|-------------|
| `project` | Project name for context |
| `branchName` | Git branch name for this feature (**不强制前缀**；按团队习惯填写) |
| `description` | One-line feature summary |
| `userStories` | List of stories to complete |
| `userStories[].id` | Unique identifier (US-001, US-002) |
| `userStories[].title` | Short descriptive title |
| `userStories[].description` | "As a [user], I want [feature] so that [benefit]" |
| `userStories[].acceptanceCriteria` | Verifiable checklist items |
| `userStories[].priority` | Execution order (1 = first) |
| `userStories[].passes` | Completion status (`false` → `true` when done) |
| `userStories[].notes` | Runtime notes added by agent |

## Story Sizing

**Each story should be completable in one context window.**

### ✅ Right-sized:
- Add a database column and migration
- Add a UI component to an existing page
- Update a server action with new logic
- Add a filter dropdown to a list

### ❌ Too large (split these):
- "Build the entire dashboard" → Split into: schema, queries, UI, filters
- "Add authentication" → Split into: schema, middleware, login UI, session

## Story Ordering

Stories execute in priority order. Earlier stories must NOT depend on later ones.

**Correct order:**
1. Schema/database changes (migrations)
2. Server actions / backend logic
3. UI components that use the backend
4. Dashboard/summary views

## Acceptance Criteria

Must be verifiable, not vague.

### ✅ Good:
- "Add `status` column to tasks table with default 'pending'"
- "Filter dropdown has options: All, Active, Completed"
- "Quality checks pass (typecheck/lint/tests as applicable)"

### ❌ Bad:
- "Works correctly"
- "User can do X easily"

**Always include（推荐）**：至少 1 条“质量门禁”标准，并写清楚如何验证。比如：

- **Typecheck passes**（示例）：
  - TypeScript：`npx tsc --noEmit`
  - Python：`mypy .`
- **Lint passes**（示例）：
  - TypeScript：`npm run lint`
  - Python：`ruff check .`
- **Tests pass**（示例）：
  - 前端：`npm test` / `vitest`
  - 后端：`pytest -q`

实践建议：把你实际跑过的命令写进该 story 的 `notes`，这样验收可复现、可审计。

## Progress Tracking

Update `passes: true` when a story is complete. Use `notes` field for runtime observations:

```json
"notes": "Used IF NOT EXISTS for migrations"
```

## Quick Reference

| Action | Command |
|--------|---------|
| Create PRD | Save to `agents/prd.json` (or your chosen path) |
| Check status | `jq '.userStories[] | {id, passes}' agents/prd.json` |
| View incomplete | `jq '.userStories[] | select(.passes == false) | {id, title, priority}' agents/prd.json` |

## Resources

See `references/` for detailed documentation:
- `agent-usage.md` - How AI agents execute PRDs (Claude Code, OpenCode, etc.)
- `workflows.md` - Sequential workflow patterns
- `output-patterns.md` - Templates and examples
