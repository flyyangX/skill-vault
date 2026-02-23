---
name: doc-exporter
description: Export Obsidian/Markdown documents to PDF and Word (.docx). Use when user asks to “导出/导出PDF/导出Word/导出docx/转换成Word/转换成PDF/打印版/生成可分享文档”, or needs batch export / merge export. PDF export uses WeasyPrint with page numbers (footer), frontmatter metadata extraction, clean task checkbox rendering, and nested list/indent compatibility. Word export uses Pandoc for high-fidelity Markdown→DOCX conversion.
---

# Doc Exporter

把 Markdown（含 Obsidian 常见写法）导出为 **PDF** 或 **Word（.docx）**。

## 脚本位置

所有脚本都在本 skill 的 `scripts/` 目录下。

**调用时需要使用绝对路径**（agent 会自动解析 skill 位置）。

## 快速用法

### 导出 PDF（单文件）

```bash
cd <markdown所在目录>
export DYLD_LIBRARY_PATH="/opt/homebrew/lib:$DYLD_LIBRARY_PATH"
export PKG_CONFIG_PATH="/opt/homebrew/lib/pkgconfig:$PKG_CONFIG_PATH"

uv run --with weasyprint --with markdown --with pyyaml \
  <doc-exporter-skill-path>/scripts/md_to_pdf.py \
  input.md output.pdf --page-numbers --margins "2.5cm 2cm"
```

**说明**：`<doc-exporter-skill-path>` 为 doc-exporter skill 的安装路径，agent 会自动定位。

### 导出 PDF（批量 / 合并）

```bash
cd <markdown所在目录>
export DYLD_LIBRARY_PATH="/opt/homebrew/lib:$DYLD_LIBRARY_PATH"
export PKG_CONFIG_PATH="/opt/homebrew/lib/pkgconfig:$PKG_CONFIG_PATH"

# 批量：每个 md 各出一个 pdf
uv run --with weasyprint --with markdown --with pyyaml \
  <doc-exporter-skill-path>/scripts/batch_convert.py \
  *.md --output-dir ./pdfs

# 合并：多个 md 合成一个 pdf
uv run --with weasyprint --with markdown --with pyyaml \
  <doc-exporter-skill-path>/scripts/merge_to_pdf.py \
  file1.md file2.md output.pdf
```

### 导出 Word（.docx）

```bash
cd <markdown所在目录>

# 单文件
<doc-exporter-skill-path>/scripts/md_to_docx.py \
  input.md output.docx

# 多文件合并为一个 docx（按顺序合并）
<doc-exporter-skill-path>/scripts/md_to_docx.py \
  file1.md file2.md file3.md output.docx
```

## 关键约束（避免踩坑）

- **用 skill 内脚本的绝对路径**：避免生成临时脚本导致样式/能力丢失。Agent 会自动定位 skill 安装位置。
- **Word 导出依赖 Pandoc**：本机已安装 `pandoc`，脚本会自动检查并给出缺失提示。
- **PDF 字体与样式**：以脚本内 CSS 为准（已针对任务列表、嵌套列表、缩进做过适配）。

## PDF 中文与迁移（避免乱码）

- **字体随 skill 打包**：`doc-exporter/fonts/` 内已包含 **思源黑体 CN（Source Han Sans SC）**，字体采用 OFL 授权可自由分发。把整个 skill 目录复制到任意电脑即可正常导出中文 PDF。
- **字体缺失时**：在 skill 的 `scripts` 下执行 `./setup_fonts.sh`，会尝试从系统字体目录复制；若系统也未安装，脚本会给出官方下载地址。详见 `fonts/README.md`。

## Word 导出样式对齐（重点）

`md_to_docx.py` 默认会在导出后自动调整 Word 的样式（字体/行距/列表缩进），让它更接近 PDF 的最终版观感。

- **字体预设**：
  - `--preset sourcehan`：`Source Han Sans SC`（思源黑体，默认）
  - `--preset sfpro`：`SF Pro` + `PingFang SC`
- **行距**：`--line-height 1.5`（默认 1.5）
- **如果你自己有 Word 模板**：用 `--reference-doc your-template.docx`，则以你的模板为准（脚本不会再强行改样式）。

