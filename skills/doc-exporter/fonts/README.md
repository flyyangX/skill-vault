# PDF 导出配套中文字体

本目录存放 **思源黑体 CN（Source Han Sans SC）**，用于 Markdown → PDF 的中文渲染。  
字体文件已随 skill 打包，直接使用无需额外安装。

## 包含文件

| 文件 | 用途 |
|------|------|
| `思源黑体CN-Regular.otf` | 正文 |
| `思源黑体CN-Bold.otf` | 标题 / 加粗 |

> 思源黑体 CN 采用 [SIL Open Font License](https://scripts.sil.org/OFL) 授权，可随项目自由分发。

## 字体缺失时的补全方式

若字体文件不在本目录，运行 `scripts/setup_fonts.sh`：

```bash
/path/to/doc-exporter/scripts/setup_fonts.sh
```

脚本会依次尝试：
1. 从本机 `~/Library/Fonts/` 复制（已安装思源黑体 CN）  
2. 给出官方下载地址，手动复制即可

也可直接从 [Adobe/Google 思源黑体官方仓库](https://github.com/adobe-fonts/source-han-sans/releases) 下载，取 CN（Simplified Chinese）的 Regular 和 Bold 两个 OTF 放入本目录。
