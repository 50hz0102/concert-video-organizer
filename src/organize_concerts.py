#!/usr/bin/env python3
"""
concert-video-organizer — Local Offline Concert Video Organizer for macOS
Zero AI API cost | Apple Silicon Metal GPU (whisper.cpp) + Free Public Lyrics APIs

Naming convention:
  Folder: {Band} {YYYY-MM-DD} {Location}
  Video : {Song Title}.mov (no numeric prefix; duplicates get (2); unmatched get 待确认_HH-MM-SS.mov)
"""

import argparse
import concurrent.futures
import csv
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
BASE_DIR = SRC_DIR.parent
TOOLS_DIR = BASE_DIR / ".tools"
EXTRACT_WAV_BIN = TOOLS_DIR / "extract_wav"
WHISPER_BIN = TOOLS_DIR / "whisper-cli"
WHISPER_MODEL = TOOLS_DIR / "models" / "ggml-large-v3-turbo-q5_0.bin"
CACHE_DIR = TOOLS_DIR / "cache"
BANDS_CACHE_DIR = CACHE_DIR / "bands"
TRANSCRIPT_CACHE_FILE = CACHE_DIR / "transcripts.json"
GEO_CACHE_FILE = CACHE_DIR / "geo.json"
LYRICS_QUERY_CACHE_FILE = CACHE_DIR / "lyrics_queries.json"

UA = "concert-video-organizer/1.0 (https://github.com/50hz0102/concert-video-organizer)"
BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "up", "about", "into", "over", "after", "is", "are",
    "was", "were", "be", "been", "being", "have", "has", "had", "do", "does",
    "did", "will", "would", "shall", "should", "can", "could", "may", "might",
    "must", "i", "me", "my", "you", "your", "he", "him", "his", "she", "her",
    "it", "its", "we", "us", "our", "they", "them", "their", "this", "that",
    "these", "those", "not", "no", "so", "if", "as", "just", "now", "all",
    "out", "down", "back", "like", "know", "got", "get", "go", "going", "gonna",
    "wanna", "dont", "cant", "im", "youre", "thats", "ive", "ill",
    "oh", "ooh", "ah", "ahh", "yeah", "yea", "hey", "la", "na", "da", "whoa",
    "baby", "well", "when", "what", "where", "why", "how", "who", "then", "than",
    "here", "there", "one", "two", "see", "say", "said", "let", "make", "take",
    "come", "came", "feel", "want", "way", "day", "time", "man", "girl", "love",
}

APPLAUSE_NOISE_WORDS = {
    "thank", "thanks", "thankyou", "very", "much", "music", "cheering", "applause",
    "woo", "woohoo", "alright", "everybody", "everyone", "good", "evening", "night",
    "hello", "hi", "shanghai", "tokyo", "london", "please", "okay", "ok", "guys",
    "ladies", "gentlemen", "welcome", "awesome", "amazing", "cheers", "bye", "goodbye",
}

HALLUCINATION_PATTERNS = [
    r"thank\s+you\s+(very\s+much\s+)?for\s+watching",
    r"thanks\s+for\s+watching",
    r"please\s+subscribe",
    r"like\s+and\s+subscribe",
    r"subtitles\s+by",
    r"amara\.org",
    r"fema\.org",
    r"transcription\s+by",
    r"mbc\s*뉴스",
    r"ご視聴ありがとうございました",
    r"チャンネル登録",
    r"字幕由",
    r"感谢观看",
    r"谢谢观看",
    r"请订阅",
    r"^\s*\[.*\]\s*$",
    r"^\s*\(.*\)\s*$",
    r"^\s*♪+\s*$",
]

# Offline lookup table for major music festivals & cities (instant, zero network needed)
OFFLINE_GEO_PLACES = [
    # Major music festivals (tighter radius checked first)
    ("Fuji Rock", 36.805, 138.782, 8.0),
    ("Glastonbury", 51.153, -2.585, 8.0),
    ("Primavera", 41.409, 2.223, 3.0),
    ("Pentaport", 37.406, 126.632, 4.0),
    ("Coachella", 33.680, -116.238, 6.0),
    ("Summer Sonic", 35.647, 140.035, 5.0),
    # Major live music cities
    ("上海", 31.230, 121.474, 45.0),
    ("北京", 39.904, 116.407, 50.0),
    ("杭州", 30.274, 120.155, 35.0),
    ("广州", 23.129, 113.264, 40.0),
    ("深圳", 22.543, 114.058, 35.0),
    ("成都", 30.573, 104.067, 40.0),
    ("南京", 32.060, 118.797, 35.0),
    ("厦门", 24.480, 118.089, 30.0),
    ("武汉", 30.593, 114.305, 40.0),
    ("西安", 34.342, 108.940, 35.0),
    ("宁波", 29.868, 121.544, 35.0),
    ("苏州", 31.299, 120.585, 30.0),
    ("重庆", 29.563, 106.552, 40.0),
    ("香港", 22.319, 114.169, 25.0),
    ("澳门", 22.199, 113.544, 15.0),
    ("台北", 25.033, 121.565, 25.0),
    ("东京", 35.676, 139.650, 35.0),
    ("大阪", 34.694, 135.502, 30.0),
    ("首尔", 37.567, 126.978, 25.0),
    ("仁川", 37.456, 126.705, 20.0),
    ("London", 51.507, -0.128, 30.0),
    ("Manchester", 53.481, -2.243, 20.0),
    ("Barcelona", 41.387, 2.169, 20.0),
    ("Paris", 48.857, 2.352, 25.0),
    ("Berlin", 52.520, 13.405, 25.0),
    ("New York", 40.713, -74.006, 30.0),
    ("Los Angeles", 34.052, -118.244, 35.0),
    ("Singapore", 1.352, 103.820, 22.0),
    ("Bangkok", 13.756, 100.502, 30.0),
    ("Melbourne", -37.814, 144.963, 30.0),
    ("Sydney", -33.869, 151.209, 30.0),
]

_GEO_CONSECUTIVE_FAILS = 0


def load_json(path: Path, default):
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def curl_json(url: str, headers=None, timeout: int = 12):
    cmd = ["curl", "-sS", "-L", "-m", str(timeout), url]
    hdrs = headers or {"User-Agent": UA}
    for k, v in hdrs.items():
        cmd.extend(["-H", f"{k}: {v}"])
    try:
        proc = subprocess.run(cmd, capture_output=True)
        if proc.returncode != 0:
            return None
        text = proc.stdout.decode("utf-8", errors="replace").strip()
        if not text:
            return None
        return json.loads(text)
    except Exception:
        return None


def sanitize_filename(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]+', " ", name)
    name = re.sub(r"\s+", " ", name).strip().strip(".")
    return name[:120] if name else "未命名"


def haversine_km(lat1, lon1, lat2, lon2):
    if None in (lat1, lon1, lat2, lon2):
        return 0.0
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def parse_dt(iso_str: str, epoch: float) -> datetime:
    if iso_str:
        m = re.match(r"(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}:\d{2})", iso_str)
        if m:
            try:
                return datetime.strptime(f"{m.group(1)} {m.group(2)}", "%Y-%m-%d %H:%M:%S")
            except Exception:
                pass
    if epoch and epoch > 0:
        return datetime.fromtimestamp(epoch)
    return datetime.now()


def clean_whisper_text(raw: str) -> str:
    lines = []
    for line in raw.splitlines():
        line = re.sub(r"\[[^\]]*\]", " ", line)
        line = re.sub(r"\([^\)]*\)", " ", line)
        line = line.replace("♪", " ").replace("♫", " ").strip()
        if not line:
            continue
        low = line.lower()
        if any(re.search(pat, low) for pat in HALLUCINATION_PATTERNS):
            continue
        lines.append(line)
    dedup = []
    for ln in lines:
        if len(dedup) >= 2 and dedup[-1].lower() == ln.lower() and dedup[-2].lower() == ln.lower():
            continue
        dedup.append(ln)
    text = " ".join(dedup)
    return re.sub(r"\s+", " ", text).strip()


def has_cjk(s: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", s))


def tokenize(text: str):
    text = text.lower()
    text = re.sub(r"['’`]", "", text)
    tokens = []
    for w in re.findall(r"[a-z]{2,}", text):
        tokens.append(w)
    for run in re.findall(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]+", text):
        if len(run) == 1:
            tokens.append(run)
        else:
            for i in range(len(run) - 1):
                tokens.append(run[i : i + 2])
    return tokens


def content_tokens(text: str):
    return [t for t in tokenize(text) if t not in STOPWORDS]


def has_enough_lyric_signal(transcript: str) -> bool:
    """Reject pure applause/banter like 'Thank you. So' that trigger false artist matches."""
    if not transcript or len(transcript.strip()) < 8:
        return False
    if has_cjk(transcript):
        cleaned = re.sub(r"(谢谢大家|非常感谢|谢谢你们|谢谢|晚上好|大家好|你好|拜拜|鼓掌|欢呼|音乐)", "", transcript)
        cjk_chars = re.findall(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]", cleaned)
        return len(set(cjk_chars)) >= 5
    all_words = tokenize(transcript)
    words = [
        w for w in all_words
        if len(w) >= 3 and w not in STOPWORDS and w not in APPLAUSE_NOISE_WORDS
    ]
    return len(all_words) >= 5 and len(set(words)) >= 3


def normalize_artist(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip())


def artist_key(name: str) -> str:
    return re.sub(r"[^a-z0-9\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af]+", "", name.lower())


def clean_track_title(title: str, artist: str = "") -> str:
    t = title.strip()
    t = re.sub(r"^\d{1,2}\s*\.\s*", "", t).strip()
    if artist:
        m = re.match(r"^(.+?)\s*-\s+(.+)$", t)
        if m and artist_key(m.group(1)) and (
            artist_key(m.group(1)) in artist_key(artist)
            or artist_key(artist) in artist_key(m.group(1))
        ):
            t = m.group(2).strip()
    t = re.sub(
        r"\s*[\(\[](?:[^)\]]*(?:remaster|deluxe|version|mix|edit|single|album|mono|stereo|"
        r"live|demo|bonus|anniversary|explicit|instrumental|acoustic|soundtrack|ost|official|"
        r"lyric\s*video|audio|digital\s*master|pool\s*sessions|itunes\s*session|口白|"
        r"from\s+the\s+series)[^)\]]*)[\)\]]",
        "",
        t,
        flags=re.I,
    )
    t = re.sub(
        r"\s*-\s*(?:\d{4}\s+)?(?:remaster(?:ed)?|live.*|.*version|.*mix|single.*|radio edit|mono|stereo|official.*).*$",
        "",
        t,
        flags=re.I,
    )
    return re.sub(r"\s+", " ", t).strip()


def reverse_geocode(lat, lon, geo_cache: dict) -> str:
    global _GEO_CONSECUTIVE_FAILS
    if lat is None or lon is None:
        return ""
    for label, clat, clon, rad_km in OFFLINE_GEO_PLACES:
        if haversine_km(lat, lon, clat, clon) <= rad_km:
            return label
    key = f"{lat:.3f},{lon:.3f}"
    if key in geo_cache and geo_cache[key]:
        return geo_cache[key].split("·")[0]
    if _GEO_CONSECUTIVE_FAILS >= 2:
        return ""
    url = (
        f"https://nominatim.openstreetmap.org/reverse?"
        f"lat={lat:.5f}&lon={lon:.5f}&format=json&accept-language=zh-CN,en"
    )
    data = curl_json(url, headers={"User-Agent": UA}, timeout=3)
    place = ""
    if isinstance(data, dict):
        _GEO_CONSECUTIVE_FAILS = 0
        addr = data.get("address", {})
        city = addr.get("city") or addr.get("town") or addr.get("state") or addr.get("county") or ""
        place = re.sub(r"(市|区|县)$", "", city).strip() if city else ""
    else:
        _GEO_CONSECUTIVE_FAILS += 1
    if place:
        geo_cache[key] = place
    time.sleep(0.5)
    return place


def run_whisper(wav_path: str) -> str:
    if not wav_path or not os.path.exists(wav_path):
        return ""
    cmd = [
        str(WHISPER_BIN),
        "-m", str(WHISPER_MODEL),
        "-f", wav_path,
        "-l", "auto",
        "-t", "4",
        "-nt",
        "-np",
        "-mc", "0",
        "-et", "2.4",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        proc = subprocess.run([cmd[0], "-ng"] + cmd[1:], capture_output=True)
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", errors="replace").strip()[:200]
            print(f"      [警告] whisper-cli 运行失败 (code={proc.returncode}): {err}", flush=True)
            return ""
    return clean_whisper_text(proc.stdout.decode("utf-8", errors="replace"))


def group_into_sessions(videos: list, gap_minutes: float = 35.0):
    sessions = []
    for v in videos:
        dt = parse_dt(v.get("creationDateISO", ""), v.get("creationEpoch", 0))
        v["_dt"] = dt
        v["_date_str"] = dt.strftime("%Y-%m-%d")

        if not sessions:
            sessions.append([v])
            continue

        prev = sessions[-1][-1]
        prev_dt = prev["_dt"]
        gap_min = (dt - prev_dt).total_seconds() / 60.0
        dist_km = haversine_km(prev.get("lat"), prev.get("lon"), v.get("lat"), v.get("lon"))

        same_day = dt.date() == prev_dt.date()
        midnight_encore = (
            dt.date() == prev_dt.date() + timedelta(days=1)
            and dt.hour < 4
            and gap_min <= gap_minutes
        )

        if (same_day or midnight_encore) and gap_min <= gap_minutes and dist_km <= 2.0:
            sessions[-1].append(v)
        else:
            sessions.append([v])
    return sessions


def extract_search_phrases(transcript: str, max_phrases: int = 3):
    if not transcript or len(transcript) < 8:
        return []
    phrases = []
    if has_cjk(transcript):
        chunks = re.split(r"[，。！？,.!?\s]+", transcript)
        chunks = [c.strip() for c in chunks if len(c.strip()) >= 5]
        chunks.sort(key=lambda c: len(c), reverse=True)
        for c in chunks[:max_phrases]:
            phrases.append(c[:18])
        return phrases

    words = re.findall(r"[A-Za-z']+", transcript)
    if len(words) < 4:
        return [transcript]

    win_size = min(6, len(words))
    scored = []
    for i in range(0, max(1, len(words) - win_size + 1), 2):
        w = words[i : i + win_size]
        uniq_content = {
            x.lower().replace("'", "")
            for x in w
            if x.lower().replace("'", "") not in STOPWORDS and len(x) >= 3
        }
        if len(uniq_content) < 2:
            continue
        score = len(uniq_content) * 2.0 + sum(len(x) for x in uniq_content) * 0.2
        scored.append((score, i, " ".join(w)))
    scored.sort(reverse=True)

    used_indices = []
    for _, idx, ph in scored:
        if any(abs(idx - u) < 4 for u in used_indices):
            continue
        phrases.append(ph)
        used_indices.append(idx)
        if len(phrases) >= max_phrases:
            break
    if not phrases and len(words) >= 4:
        phrases.append(" ".join(words[:6]))
    return phrases


def search_lrclib_phrase(phrase: str, q_cache: dict, limit: int = 6):
    """Free open-source LRCLIB search (no API key)."""
    ckey = f"lrc:{phrase.lower()}:{limit}"
    if ckey in q_cache:
        return q_cache[ckey]
    url = "https://lrclib.net/api/search?" + urllib.parse.urlencode({"q": phrase})
    data = curl_json(url, headers={"User-Agent": UA}, timeout=12)
    hits = []
    if isinstance(data, list):
        for item in data[:limit]:
            lyrics = item.get("plainLyrics") or ""
            artist = normalize_artist(item.get("artistName") or "")
            title = clean_track_title(item.get("trackName") or "", artist)
            if artist and title and lyrics:
                hits.append({
                    "artist": artist,
                    "title": title,
                    "source": "lrclib",
                    "snippet": lyrics,
                })
    q_cache[ckey] = hits
    time.sleep(0.25)
    return hits


def search_qqmusic_lyrics(phrase: str, q_cache: dict, limit: int = 8):
    """Optional public full-text lyrics search (strong EN/ZH/JA/KO recall)."""
    ckey = f"qq:{phrase.lower()}:{limit}"
    if ckey in q_cache:
        return q_cache[ckey]
    url = (
        "https://c.y.qq.com/soso/fcgi-bin/client_search_cp?"
        + urllib.parse.urlencode({"p": "1", "n": str(limit), "w": phrase, "t": "7", "format": "json"})
    )
    data = curl_json(url, headers={"User-Agent": BROWSER_UA, "Referer": "https://y.qq.com/"}, timeout=12)
    hits = []
    if isinstance(data, dict) and data.get("code") == 0:
        lst = ((data.get("data") or {}).get("lyric") or {}).get("list") or []
        for item in lst:
            title = html.unescape(item.get("songname") or "").strip()
            singers = item.get("singer") or []
            artist = html.unescape(singers[0].get("name") or "").strip() if singers else ""
            raw_content = html.unescape(item.get("content") or "")
            lyrics = re.sub(r"</?em>", "", raw_content.replace("\\n", "\n"))
            if artist and title:
                norm_art = normalize_artist(artist)
                hits.append({
                    "artist": norm_art,
                    "title": clean_track_title(title, norm_art),
                    "source": "qqmusic_lyrics",
                    "snippet": lyrics,
                })
    q_cache[ckey] = hits
    time.sleep(0.35)
    return hits


def search_lyrics_providers(phrase: str, q_cache: dict, source_mode: str = "all", limit: int = 6):
    hits = []
    if source_mode in ("all", "qqmusic"):
        hits.extend(search_qqmusic_lyrics(phrase, q_cache, limit=limit))
    if source_mode in ("all", "lrclib") and (source_mode == "lrclib" or not hits):
        hits.extend(search_lrclib_phrase(phrase, q_cache, limit=limit))
    return hits


def fetch_lrclib_track(artist: str, title: str):
    url = "https://lrclib.net/api/search?" + urllib.parse.urlencode(
        {"artist_name": artist, "track_name": title}
    )
    data = curl_json(url, headers={"User-Agent": UA}, timeout=12)
    if not isinstance(data, list):
        return None
    ak = artist_key(artist)
    for item in data:
        if not item.get("plainLyrics"):
            continue
        ia = item.get("artistName", "")
        if ak and (ak in artist_key(ia) or artist_key(ia) in ak):
            norm_art = normalize_artist(ia)
            return {
                "artist": norm_art,
                "title": clean_track_title(item.get("trackName", title), norm_art),
                "lyrics": item.get("plainLyrics", ""),
            }
    for item in data:
        if item.get("plainLyrics"):
            norm_art = normalize_artist(item.get("artistName", artist))
            return {
                "artist": norm_art,
                "title": clean_track_title(item.get("trackName", title), norm_art),
                "lyrics": item.get("plainLyrics", ""),
            }
    return None


def fetch_band_catalog(band_name: str, source_mode: str = "all") -> list:
    """Fetch & permanently cache a band's lyrics catalog from LRCLIB + iTunes (+ optional QQMusic)."""
    BANDS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    bkey = hashlib.md5(artist_key(band_name).encode("utf-8")).hexdigest()[:12]
    cache_file = BANDS_CACHE_DIR / f"{sanitize_filename(band_name)}_{bkey}.json"
    if cache_file.exists():
        cached = load_json(cache_file, None)
        if cached and isinstance(cached, dict) and cached.get("tracks"):
            return cached["tracks"]

    print(f"    -> 正在拉取「{band_name}」公开歌词曲库（首次拉取，之后本地缓存）...", flush=True)
    ak = artist_key(band_name)
    tracks_by_title = {}

    def add_track(title, lyrics, artist_actual=band_name):
        ct = clean_track_title(title, artist_actual or band_name)
        if not ct or not lyrics or len(lyrics.strip()) < 30:
            return
        tk = ct.lower()
        if tk not in tracks_by_title or len(lyrics) > len(tracks_by_title[tk]["lyrics"]):
            tracks_by_title[tk] = {"title": ct, "artist": artist_actual, "lyrics": lyrics}

    # 1. Direct LRCLIB query
    url1 = "https://lrclib.net/api/search?q=" + urllib.parse.quote(band_name)
    res1 = curl_json(url1, headers={"User-Agent": UA}, timeout=15)
    if isinstance(res1, list):
        for item in res1:
            ia = item.get("artistName", "")
            if ak and not (ak in artist_key(ia) or artist_key(ia) in ak):
                continue
            add_track(item.get("trackName", ""), item.get("plainLyrics", ""), ia)

    # 2. Optional QQMusic lyrics search (helps CJK & global indie)
    if source_mode in ("all", "qqmusic"):
        qq_hits = search_qqmusic_lyrics(band_name, {}, limit=40)
        for h in qq_hits:
            if ak and not (ak in artist_key(h["artist"]) or artist_key(h["artist"]) in ak):
                continue
            add_track(h["title"], h.get("snippet", ""), h["artist"])

    # 3. iTunes Search API track list -> parallel LRCLIB fetch
    itunes_titles = []
    url2 = "https://itunes.apple.com/search?" + urllib.parse.urlencode({
        "term": band_name,
        "entity": "song",
        "attribute": "artistTerm",
        "limit": "200",
    })
    res2 = curl_json(url2, headers={"User-Agent": UA}, timeout=15)
    if isinstance(res2, dict):
        seen_t = set()
        for item in res2.get("results", []):
            ia = item.get("artistName", "")
            if ak and not (ak in artist_key(ia) or artist_key(ia) in ak):
                continue
            ct = clean_track_title(item.get("trackName", ""), ia)
            if ct and ct.lower() not in seen_t and ct.lower() not in tracks_by_title:
                seen_t.add(ct.lower())
                itunes_titles.append(ct)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(fetch_lrclib_track, band_name, t) for t in itunes_titles[:90]]
        for fut in concurrent.futures.as_completed(futs):
            rec = fut.result()
            if rec and rec.get("lyrics"):
                add_track(rec["title"], rec["lyrics"], rec["artist"])

    tracks = list(tracks_by_title.values())
    print(f"    -> 已缓存「{band_name}」{len(tracks)} 首歌词。", flush=True)
    save_json(cache_file, {"band": band_name, "tracks": tracks, "fetchedAt": datetime.now().isoformat()})
    return tracks


def score_transcript_against_lyrics(transcript: str, lyrics: str, idf: dict = None) -> float:
    q_all = tokenize(transcript)
    l_all = tokenize(lyrics)
    if len(q_all) < 3 or len(l_all) < 5:
        return 0.0

    q_content = [t for t in q_all if t not in STOPWORDS]
    l_content_set = {t for t in l_all if t not in STOPWORDS}
    if not q_content or not l_content_set:
        return 0.0

    q_uniq = list(dict.fromkeys(q_content))
    exact_score = 0.0
    fuzzy_score = 0.0
    total_weight = 0.0

    for w in q_uniq:
        w_idf = idf.get(w, 2.0) if idf else 1.5
        if len(w) >= 6:
            w_idf *= 1.2
        total_weight += w_idf
        if w in l_content_set:
            exact_score += w_idf
        elif len(w) >= 4 and not has_cjk(w):
            best_r = 0.0
            for lw in l_content_set:
                if abs(len(lw) - len(w)) > 2:
                    continue
                if lw[0] != w[0] and lw[-1] != w[-1]:
                    continue
                r = SequenceMatcher(None, w, lw).ratio()
                if r > best_r:
                    best_r = r
            if best_r >= 0.78:
                fuzzy_score += w_idf * 0.55 * best_r

    if total_weight == 0:
        return 0.0

    l_bigrams = set(zip(l_all, l_all[1:]))
    l_trigrams = set(zip(l_all, l_all[1:], l_all[2:]))
    q_bigrams = set(zip(q_all, q_all[1:]))
    q_trigrams = set(zip(q_all, q_all[1:], q_all[2:]))

    matched_bi = sum(
        1 for a, b in q_bigrams if (a, b) in l_bigrams and (a not in STOPWORDS or b not in STOPWORDS)
    )
    matched_tri = sum(1 for a, b, c in q_trigrams if (a, b, c) in l_trigrams)

    l_pos = defaultdict(list)
    for idx, tok in enumerate(l_all):
        l_pos[tok].append(idx)
    near_pairs = 0
    for i in range(len(q_content) - 1):
        w1, w2 = q_content[i], q_content[i + 1]
        if w1 == w2 or w1 not in l_pos or w2 not in l_pos:
            continue
        if any(0 < (p2 - p1) <= 4 for p1 in l_pos[w1] for p2 in l_pos[w2]):
            near_pairs += 1

    token_recall = (exact_score + fuzzy_score) / total_weight
    phrase_bonus = min(1.5, matched_bi * 0.14 + matched_tri * 0.35 + near_pairs * 0.10)
    return token_recall + phrase_bonus


def build_catalog_idf(tracks: list) -> dict:
    n = max(1, len(tracks))
    df = Counter()
    for tr in tracks:
        toks = set(content_tokens(tr.get("lyrics", "") + " " + tr.get("title", "")))
        for t in toks:
            df[t] += 1
    return {t: math.log((n + 1.0) / (c + 0.5)) + 1.0 for t, c in df.items()}


def match_against_catalog(transcript: str, tracks: list, idf: dict):
    if not transcript or not tracks or not has_enough_lyric_signal(transcript):
        return None, 0.0, 0.0
    scored = []
    for tr in tracks:
        full_text = f"{tr['title']}\n{tr['lyrics']}"
        sc = score_transcript_against_lyrics(transcript, full_text, idf)
        scored.append((sc, tr["title"]))
    scored.sort(reverse=True)
    if not scored:
        return None, 0.0, 0.0
    best_sc, best_title = scored[0]
    second_sc = scored[1][0] if len(scored) > 1 else 0.0
    return best_title, best_sc, best_sc - second_sc


def discover_session_band(session_videos: list, q_cache: dict, source_mode: str = "all"):
    artist_votes = defaultdict(float)
    artist_display = {}
    artist_video_hits = defaultdict(set)

    candidates_v = sorted(session_videos, key=lambda v: len(v.get("_transcript", "")), reverse=True)[:6]
    for v in candidates_v:
        tr = v.get("_transcript", "")
        if not has_enough_lyric_signal(tr):
            continue
        phrases = extract_search_phrases(tr, max_phrases=3)
        if not phrases:
            continue
        raw_hits = []
        for ph in phrases:
            raw_hits.extend(search_lyrics_providers(ph, q_cache, source_mode=source_mode, limit=6))

        seen_at = set()
        verified_for_video = []
        for h in raw_hits:
            ak = artist_key(h["artist"])
            tk = h["title"].lower()
            if not ak or not tk or (ak, tk) in seen_at:
                continue
            seen_at.add((ak, tk))

            lyr_text = h.get("snippet", "")
            if len(lyr_text) < 120:
                rec = fetch_lrclib_track(h["artist"], h["title"])
                if rec and rec.get("lyrics"):
                    lyr_text = rec["title"] + "\n" + rec["lyrics"]
                    h["artist"] = rec["artist"]
                    h["title"] = rec["title"]
            sc = score_transcript_against_lyrics(tr, lyr_text)
            if sc >= 0.42:
                verified_for_video.append((sc, h["artist"], h["title"]))

        verified_for_video.sort(reverse=True)
        for sc, art, _ in verified_for_video[:1]:
            ak = artist_key(art)
            artist_votes[ak] += sc
            artist_display.setdefault(ak, art)
            artist_video_hits[ak].add(v["filename"])

    if not artist_votes:
        return ""

    ranked = sorted(
        artist_votes.keys(),
        key=lambda ak: (len(artist_video_hits[ak]), artist_votes[ak]),
        reverse=True,
    )
    best_ak = ranked[0]
    hit_count = len(artist_video_hits[best_ak])
    best_score = artist_votes[best_ak]
    if hit_count >= 2 or (len(session_videos) <= 3 and best_score >= 0.70) or best_score >= 1.15:
        return artist_display[best_ak]
    return ""


def load_band_overrides(csv_path: Path) -> dict:
    overrides = {}
    if not csv_path.exists():
        return overrides
    try:
        with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                sid = (row.get("场次ID") or "").strip()
                band = (row.get("乐队名(可修改)") or "").strip()
                if sid and band and band != "未识别乐队":
                    overrides[sid] = band
    except Exception:
        pass
    return overrides


def save_band_overrides_csv(csv_path: Path, session_summaries: list):
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["场次ID", "演出日期", "时间段", "地点", "视频数", "示例原文件", "乐队名(可修改)", "识别状态"])
        for s in session_summaries:
            writer.writerow([
                s["session_id"], s["date"], s["time_range"], s["place"],
                s["count"], s["sample_file"], s["band"] or "未识别乐队", s["status"],
            ])


def copy_or_move(src: Path, dst: Path, move_files: bool):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if move_files:
        shutil.move(str(src), str(dst))
    else:
        res = subprocess.run(["cp", "-cp", str(src), str(dst)], capture_output=True)
        if res.returncode != 0:
            shutil.copy2(str(src), str(dst))


def fast_video_fingerprint(path: Path) -> str:
    st = path.stat()
    size = st.st_size
    h = hashlib.sha256()
    h.update(str(size).encode("ascii"))
    chunk = 65536
    with open(path, "rb") as f:
        h.update(f.read(chunk))
        if size > chunk * 2:
            f.seek(size // 2)
            h.update(f.read(chunk))
        if size > chunk:
            f.seek(max(0, size - chunk))
            h.update(f.read(chunk))
    return h.hexdigest()


def collect_and_deduplicate_videos(input_dirs: list):
    exts = {".mov", ".mp4", ".m4v"}
    raw_files = []
    seen_real = set()
    for d in input_dirs:
        if d.is_file() and d.suffix.lower() in exts:
            rp = d.resolve()
            if rp not in seen_real:
                seen_real.add(rp)
                raw_files.append(rp)
            continue
        for root, dirs, files in os.walk(d):
            dirs[:] = [x for x in sorted(dirs) if not x.startswith(".")]
            for fn in sorted(files):
                if fn.startswith("."):
                    continue
                p = Path(root) / fn
                if p.suffix.lower() in exts:
                    rp = p.resolve()
                    if rp not in seen_real:
                        seen_real.add(rp)
                        raw_files.append(rp)

    unique_files = []
    duplicates = []
    fp_to_kept = {}
    for p in raw_files:
        try:
            fp = fast_video_fingerprint(p)
        except Exception:
            unique_files.append(p)
            continue
        if fp in fp_to_kept:
            duplicates.append((p, fp_to_kept[fp]))
        else:
            fp_to_kept[fp] = p
            unique_files.append(p)
    return unique_files, duplicates


def main():
    parser = argparse.ArgumentParser(description="Local Offline Concert Video Organizer (macOS)")
    parser.add_argument("--input", nargs="+", default=[str(BASE_DIR / "待整理")], help="Input directory(s)")
    parser.add_argument("--output", default=str(BASE_DIR / "已整理"), help="Output directory")
    parser.add_argument(
        "--mode", choices=["clone", "move", "preview"], default="clone",
        help="clone=APFS zero-space clone (default) | move=move originals | preview=dry-run report only",
    )
    parser.add_argument(
        "--lyrics-source", choices=["all", "lrclib"], default="all",
        help="all=LRCLIB + iTunes + optional QQMusic full-text (default) | lrclib=LRCLIB + iTunes only",
    )
    parser.add_argument("--gap-minutes", type=float, default=35.0, help="Session split gap in minutes")
    parser.add_argument("--clip-seconds", type=float, default=55.0, help="Audio clip length for Whisper")
    parser.add_argument("--csv", default=str(BASE_DIR / "场次乐队清单.csv"), help="Editable band override CSV")
    parser.add_argument("--report", default=str(BASE_DIR / "整理报告.txt"), help="Full report path")
    parser.add_argument("--review-summary", default=str(BASE_DIR / "复查用纯文字摘要.txt"), help="Compact text-only summary for Stage-2 AI review")
    args = parser.parse_args()

    input_dirs = [Path(p).expanduser().resolve() for p in args.input]
    output_dir = Path(args.output).expanduser().resolve()
    csv_path = Path(args.csv).expanduser().resolve()
    report_path = Path(args.report).expanduser().resolve()
    review_path = Path(args.review_summary).expanduser().resolve()

    for d in input_dirs:
        if not d.exists():
            print(f"错误：找不到输入目录 {d}")
            sys.exit(1)
    if not EXTRACT_WAV_BIN.exists() or not WHISPER_BIN.exists() or not WHISPER_MODEL.exists():
        print("错误：本地语音引擎尚未初始化，请先运行 setup.sh 或双击「1_首次安装环境.command」。")
        sys.exit(1)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    transcript_cache = load_json(TRANSCRIPT_CACHE_FILE, {})
    geo_cache = load_json(GEO_CACHE_FILE, {})
    q_cache = load_json(LYRICS_QUERY_CACHE_FILE, {})
    band_overrides = load_band_overrides(csv_path)

    print("=" * 60)
    for idx_d, d in enumerate(input_dirs, 1):
        print(f"扫描目录 {idx_d}：{d}")
    print(f"输出目录：{output_dir}  (模式：{args.mode} | 歌词源：{args.lyrics_source})")
    print("=" * 60, flush=True)

    print("\n[1/4] 正在扫描视频、自动去重，并读取拍摄时间/地点与音频片段...", flush=True)
    t0 = time.time()
    unique_files, duplicates = collect_and_deduplicate_videos(input_dirs)
    if not unique_files:
        print("没有在指定目录里找到 .mov / .mp4 / .m4v 视频文件。")
        sys.exit(0)
    if duplicates:
        print(
            f"    扫描到 {len(unique_files) + len(duplicates)} 个视频，"
            f"已自动去重跳过 {len(duplicates)} 个完全重复视频，保留 {len(unique_files)} 个独立视频。",
            flush=True,
        )
    else:
        print(f"    扫描到 {len(unique_files)} 个视频（未发现完全重复的文件）。", flush=True)

    filelist_path = Path("/tmp/concert_unique_files.txt")
    filelist_path.write_text("\n".join(str(p) for p in unique_files), encoding="utf-8")

    wav_dir = Path("/tmp/concert_organizer_wavs")
    if wav_dir.exists():
        shutil.rmtree(wav_dir, ignore_errors=True)
    wav_dir.mkdir(parents=True, exist_ok=True)
    meta_file = Path("/tmp/concert_organizer_meta.json")

    proc = subprocess.run(
        [str(EXTRACT_WAV_BIN), f"@{filelist_path}", str(wav_dir), str(meta_file), str(int(args.clip_seconds))],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not meta_file.exists():
        print("提取视频信息失败：", proc.stderr)
        sys.exit(1)

    videos = load_json(meta_file, [])
    if not videos:
        print("没有成功读取到视频信息。")
        sys.exit(0)
    print(f"    音频与元数据提取完成（共 {len(videos)} 个，耗时 {time.time() - t0:.1f}s）。", flush=True)

    print("\n[2/4] 正在本地离线听写歌词（Apple GPU / CPU 加速，0 AI 额度）...", flush=True)
    t1 = time.time()
    transcribed_new = 0
    for idx, v in enumerate(videos, 1):
        stat = os.stat(v["path"])
        tkey = f"{v['filename']}|{stat.st_size}|{int(v.get('creationEpoch', 0))}|{int(args.clip_seconds)}"
        if tkey in transcript_cache:
            v["_transcript"] = transcript_cache[tkey]
            status_tag = "已缓存"
        else:
            tr = run_whisper(v.get("wavPath", ""))
            v["_transcript"] = tr
            transcript_cache[tkey] = tr
            transcribed_new += 1
            status_tag = "新识别"
            if transcribed_new % 5 == 0:
                save_json(TRANSCRIPT_CACHE_FILE, transcript_cache)
        preview = (
            (v["_transcript"][:48] + "...")
            if len(v["_transcript"]) > 48
            else (v["_transcript"] or "(无明显人声/纯器乐)")
        )
        print(f"    ({idx}/{len(videos)}) [{status_tag}] {v['filename']} -> {preview}", flush=True)

    save_json(TRANSCRIPT_CACHE_FILE, transcript_cache)
    print(f"    离线听写完成（本次新处理 {transcribed_new} 个，耗时 {time.time() - t1:.1f}s）。", flush=True)
    shutil.rmtree(wav_dir, ignore_errors=True)

    print("\n[3/4] 正在按日期/地点自动分场次，并核对乐队与歌名...", flush=True)
    sessions = group_into_sessions(videos, gap_minutes=args.gap_minutes)
    print(f"    自动归类为 {len(sessions)} 场演出。", flush=True)

    session_summaries = []
    plan = []
    review_lines = [
        "# 纯文字复查摘要（不含原文件路径与精确经纬度，可直接交由 AI 助手做第二阶段精校）",
        "",
    ]

    for s_idx, sess in enumerate(sessions, 1):
        first_dt = sess[0]["_dt"]
        last_dt = sess[-1]["_dt"]
        date_str = first_dt.strftime("%Y-%m-%d")
        time_range = f"{first_dt.strftime('%H:%M')}-{last_dt.strftime('%H:%M')}"
        sid = f"{date_str}_{first_dt.strftime('%H%M')}"

        place = ""
        for v in sess:
            if v.get("lat") is not None and v.get("lon") is not None:
                place = reverse_geocode(v["lat"], v["lon"], geo_cache)
                break
        save_json(GEO_CACHE_FILE, geo_cache)

        print(
            f"\n  ▶ 场次 {s_idx}/{len(sessions)}：{date_str} ({time_range}) "
            f"{place or '未知地点'} · 共 {len(sess)} 个视频",
            flush=True,
        )

        band = band_overrides.get(sid, "")
        band_source = "手填确认" if band else ""
        if not band:
            band = discover_session_band(sess, q_cache, source_mode=args.lyrics_source)
            save_json(LYRICS_QUERY_CACHE_FILE, q_cache)
            band_source = "自动识别" if band else "待补充"

        if band:
            print(f"    ✓ 乐队：{band}（{band_source}）", flush=True)
            catalog = fetch_band_catalog(band, source_mode=args.lyrics_source)
            idf = build_catalog_idf(catalog)
            folder_name = sanitize_filename(f"{band} {date_str}" + (f" {place}" if place else ""))
        else:
            print("    ! 暂未自动认出乐队（可能是纯器乐或极小众现场），已记入「场次乐队清单.csv」。", flush=True)
            catalog = []
            idf = {}
            folder_name = sanitize_filename(f"未识别乐队 {date_str}" + (f" {place}" if place else ""))

        review_lines.append(
            f"## 场次 {s_idx} [{sid}] {date_str} ({time_range}) {place or '未知地点'} | 暂定：{band or '未识别'} | {len(sess)}条"
        )

        used_names = Counter()
        matched_count = 0

        for v in sess:
            ext = Path(v["filename"]).suffix.lower() or ".mov"
            tr = v.get("_transcript", "")
            song_title = None
            score = 0.0

            if catalog and tr and has_enough_lyric_signal(tr):
                cand_title, sc, mg = match_against_catalog(tr, catalog, idf)
                if cand_title and (sc >= 0.65 or (sc >= 0.50 and mg >= 0.22)):
                    song_title = cand_title
                    score = sc
                elif band:
                    ak_band = artist_key(band)
                    best_fb = (0.0, None, None)
                    for ph in extract_search_phrases(tr, max_phrases=5):
                        fb_hits = search_lyrics_providers(ph, q_cache, source_mode=args.lyrics_source, limit=10)
                        for h in fb_hits:
                            if ak_band and not (
                                ak_band in artist_key(h["artist"]) or artist_key(h["artist"]) in ak_band
                            ):
                                continue
                            fb_sc = score_transcript_against_lyrics(tr, h["title"] + "\n" + h.get("snippet", ""))
                            if fb_sc > best_fb[0]:
                                best_fb = (fb_sc, h["title"], h.get("snippet", ""))
                    if best_fb[1] and best_fb[0] >= 0.48:
                        song_title = best_fb[1]
                        score = best_fb[0]
                        catalog.append({"title": song_title, "artist": band, "lyrics": best_fb[2] or ""})
                        bkey = hashlib.md5(ak_band.encode("utf-8")).hexdigest()[:12]
                        cfile = BANDS_CACHE_DIR / f"{sanitize_filename(band)}_{bkey}.json"
                        save_json(cfile, {"band": band, "tracks": catalog, "fetchedAt": datetime.now().isoformat()})
                if song_title:
                    matched_count += 1

            if song_title:
                base = sanitize_filename(song_title)
                used_names[base.lower()] += 1
                cnt = used_names[base.lower()]
                new_name = f"{base}{ext}" if cnt == 1 else f"{base} ({cnt}){ext}"
                tag = f"✓ 命中 ({score:.2f})"
            else:
                t_hms = v["_dt"].strftime("%H-%M-%S")
                new_name = f"待确认_{t_hms}{ext}"
                tag = "? 待确认"

            dest_path = output_dir / folder_name / new_name
            plan.append({
                "session_id": sid,
                "folder": folder_name,
                "band": band or "未识别乐队",
                "date": date_str,
                "time": v["_dt"].strftime("%H:%M:%S"),
                "src": Path(v["path"]),
                "dst": dest_path,
                "orig_name": v["filename"],
                "new_name": new_name,
                "matched": bool(song_title),
                "score": score,
                "transcript": tr[:100],
            })
            print(f"      {v['filename']} ({v['_dt'].strftime('%H:%M')}) -> {new_name}  [{tag}]", flush=True)
            tr_short = tr[:110].replace("\n", " ") if tr else "(无明显人声)"
            review_lines.append(
                f"- {v['_dt'].strftime('%H:%M:%S')} | {v['filename']} -> {new_name} | 听写: {tr_short}"
            )

        review_lines.append("")
        session_summaries.append({
            "session_id": sid,
            "date": date_str,
            "time_range": time_range,
            "place": place,
            "count": len(sess),
            "sample_file": sess[0]["filename"],
            "band": band,
            "status": f"{band_source} ({matched_count}/{len(sess)} 首命中)" if band else "待补填乐队名",
        })

    save_band_overrides_csv(csv_path, session_summaries)

    print("\n[4/4] 正在写入整理结果与报告...", flush=True)
    if args.mode != "preview":
        for item in plan:
            if item["src"].resolve() == item["dst"].resolve():
                continue
            copy_or_move(item["src"], item["dst"], move_files=(args.mode == "move"))

    total = len(plan)
    hit = sum(1 for p in plan if p["matched"])
    in_desc = "  +  ".join(str(d) for d in input_dirs)
    report_lines = [
        f"演出视频离线整理报告  ({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})",
        f"输入目录：{in_desc}",
        f"输出目录：{output_dir}  (模式：{args.mode})",
        f"总计：{len(sessions)} 场演出 / {total} 个独立视频（已自动去重跳过 {len(duplicates)} 个重复文件）"
        f"/ 自动匹配歌名 {hit}/{total} ({hit * 100 // max(1, total)}%)",
        "",
        "=" * 70,
    ]
    current_folder = None
    for p in plan:
        if p["folder"] != current_folder:
            current_folder = p["folder"]
            report_lines.append(f"\n【{current_folder}】")
        mark = "✓" if p["matched"] else "？"
        report_lines.append(f"  {mark} {p['orig_name']} ({p['time']})  =>  {p['new_name']}")
        if not p["matched"] and p["transcript"]:
            report_lines.append(f"       听写片段：{p['transcript']}")

    if duplicates:
        report_lines.append("\n" + "-" * 70)
        report_lines.append(f"【已自动去重跳过，共 {len(duplicates)} 个完全重复视频】")
        for skipped, kept in duplicates:
            report_lines.append(
                f"  × 跳过：{skipped.parent.name}/{skipped.name}  （与 {kept.parent.name}/{kept.name} 完全一致）"
            )

    report_lines.append("\n" + "=" * 70)
    report_lines.append(
        f"如某场演出乐队未认出，可直接打开「{csv_path.name}」补填乐队名后重新双击运行，无需重跑语音识别（秒出结果）。"
    )

    report_path.write_text("\n".join(report_lines), encoding="utf-8")
    review_path.write_text("\n".join(review_lines), encoding="utf-8")

    print("\n" + "=" * 60)
    print(f"全部完成！共 {len(sessions)} 场 / {total} 个视频，歌名命中 {hit}/{total} ({hit * 100 // max(1, total)}%)")
    print(f"输出目录：{output_dir}")
    print(f"场次乐队表：{csv_path}")
    print(f"详细报告：{report_path}")
    print(f"纯文字复查摘要：{review_path}")
    print("=" * 60, flush=True)


if __name__ == "__main__":
    main()
