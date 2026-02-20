---
name: github-project-collector
description: "When user provides a GitHub project URL, organize it into LifeOS GitHub项目收集 with standard YAML (项目分类, version, etc.) and structured content (项目是什么、核心功能、适合我的使用场景). When user asks to update collected projects, check GitHub for new releases/README/changes, update local docs, then output a concise 更新总结 for review. Use references/template.md for doc structure, references/taxonomy.md for 项目分类 and index layout, references/update-workflow.md for update flow."
---

# GitHub 项目收集 Skill

将 GitHub 项目整理进 LifeOS 知识库，或根据仓库更新同步本地文档并输出更新总结。

## 目标目录

- **收集目录**：`LifeOS/06-知识管理/GitHub项目收集/`（以当前工作区 Vault 为根）
- **索引文件**：`00-索引.md`，按项目分类组织，含版本与一句话

## 功能一：新增项目（用户提供 GitHub 链接）

1. **解析**：从 URL 得到 `owner/repo`，必要时用 Web 或 API 获取仓库描述、README 摘要、最新 release 或默认分支。
2. **选分类**：从 [references/taxonomy.md](references/taxonomy.md) 中选或扩展「项目分类」，与用户确认若不确定。
3. **写文档**：按 [references/template.md](references/template.md) 创建 `{repo名}-{中文简短描述}.md`，YAML 必含 `项目分类`、`version`（有 release 用 tag，否则用 `main` 等），正文含「项目是什么」「核心功能」「技术栈」「适合我的使用场景」「参考」。
4. **更新索引**：在 `00-索引.md` 对应分类下增加一行（项目、版本、一句话、链接），若为新分类则补充分类说明表。

## 功能二：更新已收集项目（用户要求更新）

1. **确定范围**：用户指定某项目或「全部」，在收集目录下用 `grep` 找对应 `repo:` 或文件名。
2. **执行流程**：按 [references/update-workflow.md](references/update-workflow.md) 执行（查 GitHub 最新 version/README/变更 → 对比本地 → 若有更新则改文档与索引）。
3. **输出总结**：在对话末尾给出**更新总结**，便于检阅：
   - 哪些项目检查了、哪些有更新
   - 每个有更新项目的：旧版本 → 新版本、本次变更要点（Release 说明或 README 变更摘要）
   - 修改过的文件路径与索引变更说明

## 规范要点

- **Frontmatter**：不手写 `createTime`/`updateTime`；`date` 为收集/更新日期；YAML 特殊字符需加引号。
- **文件名**：`repo名-中文简短描述.md`，便于检索；避免与现有文件重名。
- **索引**：先有「分类说明」表，再按「项目分类」分节，每节表格含「项目、版本、一句话、链接」；可保留「按场景速查」区块。

## 参考文件

- [references/template.md](references/template.md) — 单条项目文档的 YAML 与正文结构模板
- [references/taxonomy.md](references/taxonomy.md) — 项目分类列表与索引结构
- [references/update-workflow.md](references/update-workflow.md) — 更新流程与总结输出要求
