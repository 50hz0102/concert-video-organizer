#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

clear
echo "============================================================"
echo "      演出视频全自动整理工具（本地离线 · 0 AI 额度）"
echo "============================================================"
echo ""

if [ ! -x "$SCRIPT_DIR/.tools/whisper-cli" ] || [ ! -x "$SCRIPT_DIR/.tools/extract_wav" ] || [ ! -f "$SCRIPT_DIR/.tools/models/ggml-large-v3-turbo-q5_0.bin" ]; then
    echo "检测到本地语音引擎尚未初始化，先为你自动运行首次安装..."
    echo ""
    bash "$SCRIPT_DIR/setup.sh"
    echo ""
fi

echo "命名规范："
echo "  文件夹：乐队名 YYYY-MM-DD 地点"
echo "  视频名：歌名.mov（无序号；同曲多段加 (2)；未识别标 待确认_时间.mov）"
echo ""
echo "【第 1 步】把包含演出视频的一个或多个文件夹直接拖进本窗口（支持一次拖多个），"
echo "          或直接按【回车】整理默认目录（待整理）："
read -r RAW_IN

echo ""
echo "【第 2 步】把你想输出的目标文件夹拖进窗口，或直接按【回车】输出到默认目录（已整理）："
read -r RAW_OUT

echo ""
echo "【第 3 步】选择整理方式（直接按回车默认选 1）："
echo "  1 = 安全克隆（推荐！不动原视频，苹果 APFS 硬盘几乎不占双倍空间）"
echo "  2 = 直接移动原视频（腾出原文件夹）"
echo "  3 = 仅预览报告（不动任何文件）"
read -r MODE_CHOICE

MODE="clone"
if [ "$MODE_CHOICE" = "2" ]; then
    MODE="move"
elif [ "$MODE_CHOICE" = "3" ]; then
    MODE="preview"
fi

# Safely parse multiple dragged Finder paths using Python shlex
python3 - "$SCRIPT_DIR" "$RAW_IN" "$RAW_OUT" "$MODE" <<'PY'
import shlex, subprocess, sys
from pathlib import Path

script_dir = Path(sys.argv[1])
raw_in = sys.argv[2].strip()
raw_out = sys.argv[3].strip()
mode = sys.argv[4]

if not raw_in:
    in_dirs = [str(script_dir / "待整理")]
else:
    try:
        in_dirs = shlex.split(raw_in)
    except Exception:
        in_dirs = [raw_in.strip("\"'")]

if not raw_out:
    out_dir = str(script_dir / "已整理")
else:
    try:
        parts = shlex.split(raw_out)
        out_dir = parts[0] if parts else str(script_dir / "已整理")
    except Exception:
        out_dir = raw_out.strip("\"'")

cmd = [
    "python3",
    str(script_dir / "src" / "organize_concerts.py"),
    "--input", *in_dirs,
    "--output", out_dir,
    "--mode", mode,
]
res = subprocess.run(cmd)
sys.exit(res.returncode)
PY

echo ""
echo "------------------------------------------------------------"
echo "整理完成！按回车自动打开输出文件夹。"
read -r _

OUT_OPEN="$(python3 -c '
import shlex, sys
s = sys.argv[1].strip()
if not s:
    print(sys.argv[2])
else:
    try:
        p = shlex.split(s)
        print(p[0] if p else sys.argv[2])
    except Exception:
        print(s.strip("\"\x27"))
' "$RAW_OUT" "$SCRIPT_DIR/已整理")"

open "$OUT_OPEN"
