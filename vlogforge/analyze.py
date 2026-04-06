from __future__ import annotations

import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
AUDIO_EXT = {".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass
class MediaProbe:
    path: Path
    kind: str  # video | audio | image
    duration_sec: float
    width: int
    height: int
    creation_ts: float | None
    has_audio_stream: bool


def _ffprobe_json(path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    out = subprocess.check_output(cmd, text=True)
    return json.loads(out)


def _parse_creation_time(data: dict[str, Any]) -> float | None:
    fmt = data.get("format") or {}
    tags = fmt.get("tags") or {}
    for key in ("creation_time", "com.apple.quicktime.creationdate", "date"):
        raw = tags.get(key)
        if not raw:
            continue
        # ISO-ish strings; ffprobe often uses "2024-01-02T12:34:56.000000Z"
        try:
            from datetime import datetime

            s = raw.replace("Z", "+00:00")
            dt = datetime.fromisoformat(s)
            return dt.timestamp()
        except Exception:
            continue
    return None


def probe_file(path: Path) -> MediaProbe:
    path = path.resolve()
    suf = path.suffix.lower()
    if suf in IMAGE_EXT:
        st = path.stat()
        return MediaProbe(
            path=path,
            kind="image",
            duration_sec=3.0,
            width=0,
            height=0,
            creation_ts=st.st_mtime,
            has_audio_stream=False,
        )

    data = _ffprobe_json(path)
    streams = data.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = data.get("format") or {}
    dur = float(fmt.get("duration") or 0.0)

    if v:
        w = int(v.get("width") or 0)
        h = int(v.get("height") or 0)
        kind = "video"
        if dur <= 0:
            # Some GIF-as-video edge cases
            dur = float(v.get("duration") or 0.0) or 3.0
    elif a or suf in AUDIO_EXT:
        kind = "audio"
        w, h = 0, 0
        if dur <= 0:
            dur = 3.0
    else:
        kind = "video"
        w = h = 0

    ct = _parse_creation_time(data)
    if ct is None:
        ct = path.stat().st_mtime

    return MediaProbe(
        path=path,
        kind=kind,
        duration_sec=max(dur, 0.05),
        width=w,
        height=h,
        creation_ts=ct,
        has_audio_stream=a is not None,
    )


def collect_inputs(paths: list[Path]) -> list[MediaProbe]:
    files: list[Path] = []
    for p in paths:
        p = p.expanduser().resolve()
        if p.is_dir():
            for root, _, names in os.walk(p):
                for n in names:
                    fp = Path(root) / n
                    if fp.suffix.lower() in VIDEO_EXT | AUDIO_EXT | IMAGE_EXT:
                        files.append(fp)
        elif p.is_file():
            files.append(p)
    files = sorted(set(files), key=lambda x: str(x))
    return [probe_file(f) for f in files]
