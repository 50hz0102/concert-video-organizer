# concert-video-organizer（本地离线演出视频全自动整理工具）

**专为常看 Livehouse 与音乐节的 macOS 用户打造：0 AI 付费额度、无需装 Homebrew / ffmpeg，把手机隔空投送过来的几百条 `IMG_xxxx.MOV` 自动去重、分场次、认乐队、改歌名。**

简体中文 | [English](README.md)

---

## 为什么做这个工具？

每次看完演出或音乐节，手机里都会多出一堆 `IMG_1021.MOV`，导到电脑上几个月后根本分不清是哪场、哪个乐队、唱的哪首歌。

- **普通听歌识曲（Shazam 等）在现场基本失效**：摇滚/自赏/后摇现场的混响、失真、变速与录音室母带差异太大，实测识别率接近 0%。
- **直接把几十上百 GB 视频喂给云端 AI**：慢、贵，还涉及隐私。

本工具换了一条更稳的路：**全程在你的 Mac 本地离线跑 `whisper.cpp` 听写歌词 → 用苹果原生接口读拍摄时间与 GPS → 自动去重并按场次合并 → 通过免费公开歌词库跨视频投票认乐队、匹配单曲名**。

### 整理前后对比

```text
整理前（散落在多个 AirDrop 文件夹里，夹杂大量重复）：
  文件夹A/IMG_1021.MOV
  文件夹A/IMG_1022.MOV
  文件夹B/IMG_1021.MOV   ← 重复文件

整理后（自动去重 + 苹果 APFS 零额外空间克隆，不动原件）：
  The Band 2025-07-12 东京/
  ├── Opening Song.mov
  ├── Second Song.mov
  ├── Second Song (2).mov
  └── 待确认_21-15-40.mov
```

---

## 核心功能

- **0 AI 额度 / 纯本地 GPU 加速**：调用 `whisper.cpp`（`large-v3-turbo-q5_0` 多语言模型），在 M1/M2/M3/M4 上自动启用 Metal GPU 加速（Intel Mac 自动走 CPU）。
- **零重度依赖**：不需要 Homebrew、不需要 `ffmpeg`、不需要 CMake，全部依赖 macOS 自带工具编译运行。
- **多目录自动去重**：基于文件内容哈希，自动跳过跨文件夹完全重复的视频（实测 1,054 条旧存货一次筛掉 350 个重复片）。
- **安全不占双倍硬盘**：默认使用苹果 APFS 克隆（`cp -cp`），不修改、不删除原视频，也不会把几十 GB 硬盘占用翻倍。
- **自动带地点命名**：内置离线主要城市与大型音乐节坐标表，文件夹直接按 `乐队名 YYYY-MM-DD 地点` 归档，同一乐队看过几场一眼区分。
- **双击即用，不用敲命令**：自带 `.command` 启动脚本，把视频文件夹拖进窗口按回车即可。
- **支持 CSV 补填秒重跑**：纯器乐爵士/后摇/噪音墙没自动认出乐队时，打开自动生成的 `场次乐队清单.csv` 填上乐队名再双击，已听写内容走本地缓存，几秒出结果。
- **内置「两段式复查」摘要**：自动导出不含精确经纬度和本机路径的 `复查用纯文字摘要.txt`，可配合音乐节时间表做第二阶段精校（详见 [两段式人机协作整理方法](docs/ai-review-workflow.md)）。

---

## 3 步快速上手（macOS）

### 方式一：零代码双击版（推荐）

1. 点击本页右上角 **Code → Download ZIP** 下载并解压（或 `git clone`）。
2. **首次使用**：双击 **`1_首次安装环境.command`**。脚本会自动编译本地音频提取器与 `whisper.cpp`，并下载约 547 MB 的多语言离线模型（如未装过 Xcode 命令行工具会自动弹出系统安装提示，点安装后再双击一次即可）。
3. **开始整理**：双击 **`2_一键整理演出视频.command`**，按提示把一个或多个视频文件夹拖进黑框窗口，按回车等待完成即可。

> **国内下载模型提示**：如果 HuggingFace 直连较慢，可在终端先设置镜像再跑安装：
> ```bash
> export WHISPER_MODEL_URL="https://hf-mirror.com/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin"
> bash setup.sh
> ```
> **Mac 安全弹窗提示**：首次双击 `.command` 如提示“无法打开”，右键点击文件选择「打开」即可。

### 方式二：命令行版

```bash
git clone https://github.com/50hz0102/concert-video-organizer.git
cd concert-video-organizer

# 首次初始化环境
bash setup.sh

# 整理一个或多个目录
python3 src/organize_concerts.py \
  --input ~/Desktop/演出视频1 ~/Desktop/演出视频2 \
  --output ~/Desktop/演出视频已整理 \
  --mode clone
```

---

## 实测数据参考（Apple M1 8GB）

在一批 **1,054 个历史演出视频（跨 7 年、多国专场与音乐节）** 上的实际表现：
- **自动去重**：一次筛除 350 个完全重复视频，保留 704 个独立视频；
- **本地听写速度**：约 8–10 秒/条（支持断点缓存，中途关掉下次接着跑）；
- **两段式整理最终效果**：离线初跑打底 + 纯文字/音乐节时间表复查后，**99% 的正经演出视频归入精确「乐队 + 日期 + 地点」文件夹**，人声场次单曲歌名大幅补全，零额外 API 费用。

---

## 隐私与使用说明

- **视频与音频全程留在你的 Mac 本地**，不会上传到任何服务器。
- 联网步骤仅发送极短的歌词片段与乐队名到公开歌词/曲目接口（[LRCLIB](https://lrclib.net)、iTunes Search API，以及可选的 QQ 音乐公开歌词搜索以增强中/日文识别）。如只需使用 LRCLIB + iTunes，运行命令时加 `--lyrics-source lrclib` 即可。
- 仅限**个人本地影音归档学习使用**，请遵守各公开接口的使用规范。

## 致谢与协议

- 语音识别核心基于开源项目 [whisper.cpp](https://github.com/ggml-org/whisper.cpp)（MIT License）。
- 公开歌词库基于开源社区项目 [LRCLIB](https://lrclib.net)。
- 本项目采用 [MIT License](LICENSE) 开源。
