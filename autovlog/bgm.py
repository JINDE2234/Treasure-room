from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass


@dataclass(slots=True)
class BgmOption:
    title: str
    artist: str
    preview_url: str
    source: str


STYLE_KEYWORDS: dict[str, list[str]] = {
    "清新vlog": ["acoustic", "lofi", "travel"],
    "城市感": ["city pop", "electro", "future bass"],
    "热血动感": ["edm", "dance", "workout"],
    "温暖治愈": ["piano", "ambient", "chill"],
    "搞笑活泼": ["funk", "upbeat", "ukulele"],
}


def local_bgm_options() -> list[BgmOption]:
    return [
        BgmOption("Morning Walk", "Autovlog Library", "N/A", "builtin"),
        BgmOption("Neon Jump", "Autovlog Library", "N/A", "builtin"),
        BgmOption("Summer Notebook", "Autovlog Library", "N/A", "builtin"),
    ]


def search_bgm_online(style: str, limit_per_term: int = 3) -> list[BgmOption]:
    terms = STYLE_KEYWORDS.get(style, [style])
    unique: dict[str, BgmOption] = {}
    for term in terms:
        for track in _itunes_search(term=term, limit=limit_per_term):
            key = f"{track.title}-{track.artist}"
            unique[key] = track
    return list(unique.values())[: max(5, limit_per_term * len(terms))]


def _itunes_search(term: str, limit: int) -> list[BgmOption]:
    query = urllib.parse.urlencode(
        {
            "term": term,
            "media": "music",
            "entity": "song",
            "limit": str(limit),
        }
    )
    url = f"https://itunes.apple.com/search?{query}"
    try:
        with urllib.request.urlopen(url, timeout=8) as response:
            payload = response.read().decode("utf-8")
    except Exception:
        return []

    parsed = json.loads(payload or "{}")
    results = parsed.get("results", [])
    out: list[BgmOption] = []
    for item in results:
        title = str(item.get("trackName") or "").strip()
        artist = str(item.get("artistName") or "").strip()
        preview = str(item.get("previewUrl") or "").strip()
        if not title or not artist:
            continue
        out.append(BgmOption(title=title, artist=artist, preview_url=preview or "N/A", source="itunes"))
    return out
