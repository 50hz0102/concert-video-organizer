#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
clear
bash "$SCRIPT_DIR/setup.sh"
echo ""
echo "按回车关闭窗口..."
read -r _
