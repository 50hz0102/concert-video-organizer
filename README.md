# concert-video-organizer

**Organize hundreds of messy iPhone/AirDrop live concert & festival videos on macOS — 100% locally, zero AI API cost.**

[简体中文](README_ZH.md) | English

---

## Why This Exists

If you regularly go to live shows and music festivals, your phone fills up with hundreds of `IMG_1021.MOV` clips.

- **Traditional audio fingerprinting (Shazam / AcoustID) struggles on live rock & shoegaze** because tempo, reverb, distortion, and crowd noise differ completely from studio masters.
- **Uploading hundreds of GB of videos to cloud AI is slow, expensive, and private.**

`concert-video-organizer` flips the problem around: it extracts QuickTime timestamps + GPS + short audio clips natively via macOS `AVFoundation`, transcribes lyrics **100% locally on your Mac GPU** via `whisper.cpp`, votes on the band across all clips from the same show, and renames every clip cleanly.

### Before vs. After

```text
Before (scattered across AirDrop folders, with duplicates):
  FolderA/IMG_1021.MOV
  FolderA/IMG_1022.MOV
  FolderB/IMG_1021.MOV   (duplicate!)

After (deduplicated, zero extra disk space via APFS clone):
  The Band 2025-07-12 Tokyo/
  ├── Opening Song.mov
  ├── Second Song.mov
  ├── Second Song (2).mov
  └── 待确认_21-15-40.mov
```

---

## Features

- **Zero AI API Cost**: Runs `whisper.cpp` (`large-v3-turbo-q5_0`) locally with Apple Silicon Metal GPU acceleration (CPU fallback for Intel Macs).
- **Zero Heavy Dependencies**: No Homebrew, no `ffmpeg`, no CMake, no `pip install`. Uses macOS built-in `AVFoundation`, `clang`, `swiftc`, and `python3`.
- **Automatic Multi-Folder Deduplication**: Fast SHA-256 content fingerprinting skips byte-identical duplicates across multiple folders before transcription.
- **Safe APFS Zero-Space Clone**: Defaults to `cp -cp` (Apple APFS copy-on-write clone), leaving original videos untouched without doubling disk usage.
- **Time + GPS Show Clustering**: Automatically splits concerts by time gaps and coordinates, and tags folders with an offline city/festival lookup (`{Band} {YYYY-MM-DD} {Location}`).
- **Double-Click Friendly**: Includes `.command` launchers so non-programmers can drag folders straight into Terminal.
- **Editable CSV Re-Run in Seconds**: Unrecognized bands (pure instrumental jazz, post-rock, shoegaze) are listed in `场次乐队清单.csv`. Fill in the band name and re-run — cached transcripts skip transcription and finish in seconds.
- **Built-In Stage-2 Text-Only Review Export**: Outputs an anonymized `复查用纯文字摘要.txt` (no GPS coordinates or local paths) so you can optionally combine festival timetables with any AI chat tool for 99% band accuracy. See [Two-Stage Review Workflow](docs/ai-review-workflow.md).

---

## Quick Start (macOS)

> Tested on macOS with Apple Silicon (M1/M2/M3/M4). Works on Intel Macs (CPU mode).

### Option A: Zero-Code Double-Click (Recommended)

1. Download or clone this repository.
2. Double-click **`1_首次安装环境.command`** (first time only — compiles `extract_wav` & `whisper.cpp` natively and downloads the ~547 MB multilingual Whisper model).
3. Double-click **`2_一键整理演出视频.command`**, drag in one or more video folders, and press Enter.

*(If macOS Gatekeeper blocks a `.command` file the first time, right-click → Open, or run `chmod +x *.command setup.sh` in Terminal.)*

### Option B: Terminal CLI

```bash
git clone https://github.com/50hz0102/concert-video-organizer.git
cd concert-video-organizer

# First-time setup (compiles native tools + downloads 547 MB model)
bash setup.sh

# Run organizer (supports multiple input directories)
python3 src/organize_concerts.py \
  --input ~/Desktop/ConcertVideos1 ~/Desktop/ConcertVideos2 \
  --output ~/Desktop/OrganizedConcerts \
  --mode clone
```

### Common CLI Options

| Flag | Default | Description |
|---|---|---|
| `--input` | `./待整理` | One or more folders containing `.mov` / `.mp4` / `.m4v` files |
| `--output` | `./已整理` | Destination directory |
| `--mode` | `clone` | `clone` (APFS zero-space copy) \| `move` (move originals) \| `preview` (report only) |
| `--lyrics-source` | `all` | `all` (LRCLIB + iTunes + optional QQMusic full-text for CJK/global) \| `lrclib` (LRCLIB + iTunes only) |
| `--gap-minutes` | `35` | Minutes of silence before starting a new concert session |
| `--clip-seconds` | `55` | Audio clip duration extracted per video for local Whisper |

---

## Two-Stage Workflow for Large Libraries (500–1,000+ Clips)

Offline recognition alone typically achieves high accuracy on clear vocal shows, while pure instrumental sets (post-rock, jazz, ambient, shoegaze walls of sound) or multi-stage music festivals need a fast second pass:

1. **Stage 1 (0 Cost, Local)**: Run the offline tool overnight or while away. It deduplicates, extracts timestamps/cities, transcribes locally, and caches everything.
2. **Stage 2 (5 Minutes, Text-Only)**: Open `场次乐队清单.csv` to fill in instrumental bands, or paste `复查用纯文字摘要.txt` + festival timetable screenshots to any AI assistant to split back-to-back festival sets and recover missed songs.

Full walkthrough & ready-to-copy prompt template: [docs/ai-review-workflow.md](docs/ai-review-workflow.md)

---

## Privacy & Disclaimer

- **Your videos never leave your Mac.** Audio extraction and Whisper transcription run 100% locally.
- Only short lyric snippets and band names are queried against public metadata/lyrics APIs ([LRCLIB](https://lrclib.net), iTunes Search API, and optionally QQMusic public lyric search). Use `--lyrics-source lrclib` to restrict queries to LRCLIB + iTunes only.
- Intended strictly for **personal local video archiving**. Please respect all third-party services' terms of use.

## Acknowledgments

- [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (MIT License) for blazing-fast local Metal GPU transcription on macOS.
- [LRCLIB](https://lrclib.net) for free, open community lyrics metadata.

## License

[MIT License](LICENSE)
