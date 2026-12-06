#!/bin/bash
set -euo pipefail

# Zero-Homebrew, zero-ffmpeg macOS setup script for concert-video-organizer.
# Compiles native AVFoundation extractor + whisper.cpp v1.7.3 (Apple Silicon Metal GPU / Intel CPU)
# and downloads ggml-large-v3-turbo-q5_0.bin (~547 MB).

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
TOOLS_DIR="$REPO_DIR/.tools"
MODELS_DIR="$TOOLS_DIR/models"
MODEL_FILE="$MODELS_DIR/ggml-large-v3-turbo-q5_0.bin"
MODEL_URL="${WHISPER_MODEL_URL:-https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin}"
ARCH="$(uname -m)"

echo "============================================================"
echo "  concert-video-organizer · macOS Local Environment Setup"
echo "  架构检测: $ARCH  |  无需 Homebrew / ffmpeg / CMake"
echo "============================================================"

# 1. Check Xcode Command Line Tools
if ! command -v clang++ >/dev/null 2>&1 || ! command -v swiftc >/dev/null 2>&1; then
    echo ""
    echo "未检测到 macOS 命令行编译工具（Xcode Command Line Tools）。"
    echo "正在弹出系统安装窗口，请点「安装」完成后重新运行本脚本。"
    xcode-select --install || true
    exit 1
fi

mkdir -p "$TOOLS_DIR" "$MODELS_DIR" "$REPO_DIR/待整理" "$REPO_DIR/已整理"

# 2. Build native Swift AVFoundation extractor
echo ""
echo "[1/3] 编译 macOS 原生视频元数据与音频提取器 (AVFoundation)..."
TMPDIR=/tmp swiftc -O \
    -module-cache-path /tmp/swift-module-cache \
    "$REPO_DIR/src/extract_wav.swift" \
    -o "$TOOLS_DIR/extract_wav"
echo "    ✓ 已生成: .tools/extract_wav"

# 3. Build whisper.cpp v1.7.3 natively without CMake
if [ -x "$TOOLS_DIR/whisper-cli" ]; then
    echo ""
    echo "[2/3] 检测到 .tools/whisper-cli 已存在，跳过编译。"
else
    echo ""
    echo "[2/3] 正在拉取并编译 whisper.cpp v1.7.3 (本地离线语音引擎)..."
    WORK="/tmp/cvo_whisper_build"
    SRC="$WORK/whisper.cpp"
    OBJ="$WORK/obj"
    rm -rf "$WORK"
    mkdir -p "$OBJ"

    git clone --depth 1 --branch v1.7.3 https://github.com/ggml-org/whisper.cpp.git "$SRC"

    INCS="-I$SRC/include -I$SRC/src -I$SRC/ggml/include -I$SRC/ggml/src -I$SRC/ggml/src/ggml-cpu -I$SRC/ggml/src/ggml-metal -I$SRC/ggml/src/ggml-blas -I$SRC/examples"

    if [ "$ARCH" = "arm64" ]; then
        echo "    -> 启用 Apple Silicon Metal GPU + NEON + Accelerate 加速..."
        sed -e "/__embed_ggml-common.h__/r $SRC/ggml/src/ggml-common.h" -e '/__embed_ggml-common.h__/d' \
            < "$SRC/ggml/src/ggml-metal/ggml-metal.metal" > "$OBJ/ggml-metal-embed.metal.tmp"
        sed -e "/#include \"ggml-metal-impl.h\"/r $SRC/ggml/src/ggml-metal/ggml-metal-impl.h" -e '/#include "ggml-metal-impl.h"/d' \
            < "$OBJ/ggml-metal-embed.metal.tmp" > "$OBJ/ggml-metal-embed.metal"

        cat > "$OBJ/ggml-metal-embed.s" <<EOF
.section __DATA,__ggml_metallib
.globl _ggml_metallib_start
_ggml_metallib_start:
.incbin "$OBJ/ggml-metal-embed.metal"
.globl _ggml_metallib_end
_ggml_metallib_end:
EOF
        DEFS="-DGGML_USE_CPU -DGGML_USE_METAL -DGGML_METAL_EMBED_LIBRARY -DGGML_USE_BLAS -DGGML_BLAS_USE_ACCELERATE -DACCELERATE_NEW_LAPACK -DACCELERATE_LAPACK_ILP64 -DGGML_VERSION=\"1.7.3\" -DGGML_COMMIT=\"v1.7.3\" -DWHISPER_VERSION=\"1.7.3\" -DNDEBUG"
        CFLAGS="-O3 -mcpu=apple-m1 -pthread $DEFS $INCS"
        CXXFLAGS="-O3 -std=c++17 -mcpu=apple-m1 -pthread $DEFS $INCS"

        clang -c "$OBJ/ggml-metal-embed.s" -o "$OBJ/ggml-metal-embed.o" &
        clang -c $CFLAGS -fno-objc-arc "$SRC/ggml/src/ggml-metal/ggml-metal.m" -o "$OBJ/ggml-metal.o" &
        clang++ -c $CXXFLAGS "$SRC/ggml/src/ggml-cpu/ggml-cpu-aarch64.cpp" -o "$OBJ/ggml-cpu-aarch64.o" &
        EXTRA_FRAMEWORKS="-framework Metal -framework MetalKit"
    else
        echo "    -> 启用 Intel Mac CPU + Accelerate 加速..."
        DEFS="-DGGML_USE_CPU -DGGML_USE_BLAS -DGGML_BLAS_USE_ACCELERATE -DACCELERATE_NEW_LAPACK -DACCELERATE_LAPACK_ILP64 -DGGML_VERSION=\"1.7.3\" -DGGML_COMMIT=\"v1.7.3\" -DWHISPER_VERSION=\"1.7.3\" -DNDEBUG"
        CFLAGS="-O3 -pthread $DEFS $INCS"
        CXXFLAGS="-O3 -std=c++17 -pthread $DEFS $INCS"
        EXTRA_FRAMEWORKS=""
    fi

    clang -c $CFLAGS "$SRC/ggml/src/ggml.c" -o "$OBJ/ggml.o" &
    clang -c $CFLAGS "$SRC/ggml/src/ggml-alloc.c" -o "$OBJ/ggml-alloc.o" &
    clang -c $CFLAGS "$SRC/ggml/src/ggml-quants.c" -o "$OBJ/ggml-quants.o" &
    clang -c $CFLAGS "$SRC/ggml/src/ggml-cpu/ggml-cpu.c" -o "$OBJ/ggml-cpu-c.o" &
    clang -c $CFLAGS "$SRC/ggml/src/ggml-cpu/ggml-cpu-quants.c" -o "$OBJ/ggml-cpu-quants.o" &
    wait

    clang++ -c $CXXFLAGS "$SRC/ggml/src/ggml-backend.cpp" -o "$OBJ/ggml-backend.o" &
    clang++ -c $CXXFLAGS "$SRC/ggml/src/ggml-backend-reg.cpp" -o "$OBJ/ggml-backend-reg.o" &
    clang++ -c $CXXFLAGS "$SRC/ggml/src/ggml-threading.cpp" -o "$OBJ/ggml-threading.o" &
    clang++ -c $CXXFLAGS "$SRC/ggml/src/ggml-cpu/ggml-cpu.cpp" -o "$OBJ/ggml-cpu-cpp.o" &
    clang++ -c $CXXFLAGS "$SRC/ggml/src/ggml-cpu/ggml-cpu-traits.cpp" -o "$OBJ/ggml-cpu-traits.o" &
    clang++ -c $CXXFLAGS "$SRC/ggml/src/ggml-blas/ggml-blas.cpp" -o "$OBJ/ggml-blas.o" &
    wait

    clang++ -c $CXXFLAGS "$SRC/src/whisper.cpp" -o "$OBJ/whisper.o" &
    clang++ -c $CXXFLAGS "$SRC/examples/common.cpp" -o "$OBJ/common.o" &
    clang++ -c $CXXFLAGS "$SRC/examples/common-ggml.cpp" -o "$OBJ/common-ggml.o" &
    clang++ -c $CXXFLAGS "$SRC/examples/grammar-parser.cpp" -o "$OBJ/grammar-parser.o" &
    clang++ -c $CXXFLAGS "$SRC/examples/main/main.cpp" -o "$OBJ/main.o" &
    wait

    clang++ -O3 -pthread "$OBJ"/*.o -o "$TOOLS_DIR/whisper-cli" -framework Accelerate -framework Foundation $EXTRA_FRAMEWORKS
    rm -rf "$WORK"
    echo "    ✓ 已生成: .tools/whisper-cli"
fi

# 4. Download multilingual Whisper model (~547 MB)
if [ -f "$MODEL_FILE" ] && [ "$(stat -f%z "$MODEL_FILE")" -gt 500000000 ]; then
    echo ""
    echo "[3/3] 检测到离线模型已完整下载，跳过。"
else
    echo ""
    echo "[3/3] 正在下载多语言离线语音模型 ggml-large-v3-turbo-q5_0.bin (~547 MB)..."
    echo "      （如国内直连较慢，可在运行前设置镜像：export WHISPER_MODEL_URL=https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin）"
    curl -L --fail -C - --progress-bar "$MODEL_URL" -o "$MODEL_FILE"
    echo "    ✓ 模型下载完成: .tools/models/ggml-large-v3-turbo-q5_0.bin"
fi

echo ""
echo "============================================================"
echo "  全部安装完成！以后直接双击「2_一键整理演出视频.command」即可使用。"
echo "============================================================"
