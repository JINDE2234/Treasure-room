from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path


def freesound_search_first_download(
    query: str,
    out_dir: Path,
    *,
    api_key: str | None = None,
    max_seconds: int = 240,
) -> Path | None:
    """
    Optional: download first CC0/CC-BY preview from Freesound (requires FREESOUND_API_KEY).
    Returns path to saved file or None.
    """
    key = api_key or os.environ.get("FREESOUND_API_KEY")
    if not key:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)

    params = urllib.parse.urlencode(
        {
            "query": query,
            "fields": "id,name,previews,duration,license",
            "filter": f"duration:[5 TO {max_seconds}]",
            "page_size": "5",
            "token": key,
        }
    )
    url = f"https://freesound.org/apiv2/search/text/?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "vlogforge/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    for res in payload.get("results") or []:
        previews = res.get("previews") or {}
        mp3 = previews.get("preview-hq-mp3") or previews.get("preview-lq-mp3")
        if not mp3:
            continue
        name = urllib.parse.quote(res.get("name") or "track", safe="")
        dest = out_dir / f"freesound_{res.get('id')}_{name}.mp3"
        if dest.exists():
            return dest.resolve()
        req2 = urllib.request.Request(mp3, headers={"User-Agent": "vlogforge/0.1"})
        with urllib.request.urlopen(req2, timeout=120) as r:
            dest.write_bytes(r.read())
        return dest.resolve()
    return None


def build_queries_for_preset(preset: dict) -> list[str]:
    return list(preset.get("search_queries") or [])
