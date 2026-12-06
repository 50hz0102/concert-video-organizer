# Two-Stage Workflow: 0-Cost Local Pass + Text-Only AI Review
# 两段式整理方法：本地 0 额度初跑 + 纯文字精准复查

Handling 500–1,000+ live concert clips purely with cloud AI is impractical, while a purely automated offline script struggles with two real-world edge cases:
1. **Pure instrumental sets** (jazz, post-rock, ambient, shoegaze walls of sound) have no lyrics to search.
2. **Music festivals** pack multiple artists back-to-back within 35 minutes across adjacent stages.

Combining a **local offline batch pass** with a **text-only review pass** solves both cleanly at almost zero cost.

---

## Stage 1 · Local Offline Batching (0 Quota)

Run `2_一键整理演出视频.command` (or `src/organize_concerts.py`) across all your AirDrop / backup folders:
- Deduplicates byte-identical videos automatically.
- Extracts exact filming timestamps and coarse city/festival tags.
- Transcribes every clip locally with `whisper.cpp` and caches transcripts permanently in `.tools/cache/transcripts.json`.
- Outputs three helpful files:
  - `场次乐队清单.csv` — editable table of all detected concert sessions.
  - `整理报告.txt` — full mapping report + duplicate list.
  - `复查用纯文字摘要.txt` — compact, anonymized text summary (dates, timestamps, coarse city/festival, and transcript snippets; **no local paths or exact GPS**).

---

## Stage 2 · Fast Human + AI Text-Only Refinement

### Case A: Pure Instrumental Solo Shows (Fastest — 1 Minute)

Open `场次乐队清单.csv` in Numbers or Excel, look at the date & city of any `未识别乐队` row, fill in the band name in the `乐队名(可修改)` column, save, and double-click `2_一键整理演出视频.command` again.

Because transcripts are cached locally, re-running skips Whisper completely and re-organizes everything in a few seconds.

### Case B: Multi-Stage Music Festivals & Missed Vocal Songs

If you want to split back-to-back festival sets or recover missed songs where live vocals were slightly mis-transcribed:

1. Open `复查用纯文字摘要.txt`.
2. Copy the sessions you want reviewed (optionally attach screenshots of that festival's official timetable) and send them to your favorite AI assistant with a prompt like:

```text
Below is a text-only summary of my live concert videos (date, exact timestamp, city/festival, current auto-guess, and local Whisper lyric transcript).
Please help me review and fix:
1. Any misidentified bands (cross-check lyric fragments against concert dates & festival schedules).
2. Back-to-back festival sets that got merged into one session.
3. Unmatched clips whose lyric fragments clearly match a real song by that band (do NOT guess if uncertain — keep uncertain ones as 待确认).
4. Any obvious non-concert daily/chat clips mixed in.

Please output a clean list of corrections by session & filename.
```

3. Apply the verified band names back into `场次乐队清单.csv` (or rename the few remaining clips directly in Finder).

---

## Why This Works So Well

- **99% of the heavy lifting** (scanning GBs of video, decoding audio, running Whisper across hundreds of clips) runs **locally for free**.
- **Only tiny plain text** (a few KB of timestamps and transcript snippets) is ever reviewed manually or with an AI assistant.
- **Zero risk to original files** thanks to APFS zero-space cloning (`cp -cp`) until you verify playback and empty the Trash yourself.
