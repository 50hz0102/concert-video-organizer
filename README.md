# concert-video-organizer

**Organize hundreds of messy iPhone/AirDrop live concert & festival videos on macOS — 100% locally, zero AI API cost.**

[简体中文](README_ZH.md) | English

---

## Why This Exists

If you regularly go to live shows and music festivals, your phone fills up with hundreds of `IMG_1021.MOV` clips.

- **Traditional audio fingerprinting (Shazam / AcoustID) struggles on live rock & shoegaze** because tempo, reverb, distortion, and crowd noise differ completely from studio masters.
- **Uploading hundreds of GB of videos to cloud AI is slow, expensive, and private.**
- **Purely automated scripts also have hard limits**: pure instrumental sets (jazz, post-rock, ambient, shoegaze walls of sound) have no lyrics to match, and back-to-back music festival stages often fall within the same 35-minute window.

`concert-video-organizer` solves this with a **two-stage human + AI workflow**:
1. **Stage 1 (100% Local, Zero API Cost)**: Extracts timestamps, GPS, and audio clips natively via macOS `AVFoundation`, deduplicates across folders, transcribes locally on your Mac GPU with `whisper.cpp`, and clusters shows automatically.
2. **Stage 2 (5 Minutes, Text-Only Refinement)**: Feeds only a tiny anonymized text summary (`复查用纯文字摘要.txt`, a few KB — zero video uploads) plus optional festival timetable screenshots to any AI assistant to hit ~99% band accuracy.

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

## Two-Stage Human + AI Workflow (Recommended for 100–1,000+ Clips)

### Stage 1 · Local Offline Batching (Zero AI Quota)
Run `2_一键整理演出视频.command` (or `src/organize_concerts.py`) across your folders. It does all the heavy lifting locally and outputs two clean handoff files:
- **`场次乐队清单.csv`**: Editable session table — fill in any pure-instrumental band names and re-run in seconds using cached transcripts.
- **`复查用纯文字摘要.txt`**: Compact, anonymized text summary (date, exact timestamp, city/festival, auto-guess, and short Whisper lyric snippet — **no local paths or exact GPS**).

### Stage 2 · Text-Only Review + Festival Timetables (5 Minutes)
Instead of uploading gigabytes of video, drop **`复查用纯文字摘要.txt`** into any AI chat tool (ChatGPT / Claude / Gemini / Antigravity):
1. **Fix false matches & recover vocal songs**: Cross-check concert dates and lyric snippets to fix misidentified bands, recover muffled vocal tracks, and separate accidental travel/daily clips.
2. **Split multi-stage festivals effortlessly**: Attach screenshots of a festival's official timetable so the AI can match your exact timestamps to the right stage and artist.
3. **Fill in pure instrumental shows**: Give a one-line note (e.g. *"May 10 was Band X, Sep 20 was Band Y"*) and apply via `场次乐队清单.csv` (or an APFS clone script) in 2 seconds without touching originals.

> **Ready-to-copy prompt for Stage 2** (full guide in [docs/ai-review-workflow.md](docs/ai-review-workflow.md)):
> ```text
> Below is a text-only summary of my live concert videos (date, exact timestamp, city/festival, current auto-guess, and local Whisper lyric transcript).
> Please help me review and fix:
> 1. Any misidentified bands (cross-check lyric fragments against concert dates & festival schedules).
> 2. Back-to-back festival sets merged into one session.
> 3. Unmatched clips whose lyric fragments clearly match a real song by that band (do NOT guess if uncertain — keep uncertain ones as 待确认).
> 4. Any non-concert daily/chat clips mixed in.
> ```

### Real-World Benchmark (Apple M1, 8 GB RAM)
Tested on a **1,054-video personal archive** spanning 7 years of solo shows and international music festivals:
- **Deduplication**: Automatically removed **350** byte-identical duplicates across 3 folders before transcription.
- **Local Whisper speed**: ~8–10 sec/video (cached permanently for instant resume & re-runs).
- **Two-stage accuracy**: **99%** of concert videos organized into exact `{Band} {YYYY-MM-DD} {Location}` folders, with zero cloud video uploads and zero transcription API cost.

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
