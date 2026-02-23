#!/usr/bin/env bash
# 将思源黑体 CN（Source Han Sans SC）复制到 skill 的 fonts 目录。
# 字体已随 skill 打包；仅在 fonts/ 内字体缺失时需要运行本脚本。

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
FONTS_DIR="$(cd "$SCRIPT_DIR/.." && pwd)/fonts"
mkdir -p "$FONTS_DIR"

SRC_REG="$HOME/Library/Fonts/思源黑体CN-Regular.otf"
SRC_BOLD="$HOME/Library/Fonts/思源黑体CN-Bold.otf"

if [[ -f "$FONTS_DIR/思源黑体CN-Regular.otf" && -f "$FONTS_DIR/思源黑体CN-Bold.otf" ]]; then
  echo "字体已存在: $FONTS_DIR"
  exit 0
fi

if [[ -f "$SRC_REG" && -f "$SRC_BOLD" ]]; then
  cp "$SRC_REG" "$SRC_BOLD" "$FONTS_DIR/"
  echo "已安装到: $FONTS_DIR"
else
  echo "未找到系统字体，请手动安装："
  echo "  下载地址: https://github.com/adobe-fonts/source-han-sans/releases"
  echo "  下载 CN 版本的 Regular.otf 和 Bold.otf，放入 $FONTS_DIR"
  exit 1
fi
