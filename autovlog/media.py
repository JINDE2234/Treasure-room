from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path

from autovlog.models import MediaAsset


def _run_ffprobe(path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration:format_tags=creation_time:stream=codec_type,width,height",
        "-of",
        "json",
        str(path),
    ]
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path}: {completed.stderr.strip()}")
    return json.loads(completed.stdout or "{}")


def _parse_creation_time(value: str | None) -> float:
    if not value:
        return 0.0
    try:
        ts = value.replace("Z", "+00:00")
        return datetime.fromisoformat(ts).timestamp()
    except ValueError:
        return 0.0


def probe_media(path: Path, image_default_duration: float = 3.0) -> MediaAsset:
    if not path.exists():
        raise FileNotFoundError(path)

    info = _run_ffprobe(path)
    streams = info.get("streams", [])
    format_info = info.get("format", {})

    has_video_stream = any(s.get("codec_type") == "video" for s in streams)
    has_audio_stream = any(s.get("codec_type") == "audio" for s in streams)
    width = 0
    height = 0
    for stream in streams:
        if stream.get("codec_type") == "video":
            width = int(stream.get("width") or 0)
            height = int(stream.get("height") or 0)
            break

    media_type = "unknown"
    if has_video_stream and not _is_image_path(path):
        media_type = "video"
    elif has_video_stream and _is_image_path(path):
        media_type = "image"
    elif has_audio_stream:
        media_type = "audio"

    raw_duration = float(format_info.get("duration") or 0.0)
    duration = raw_duration
    if media_type == "image":
        duration = image_default_duration

    creation_ts = _parse_creation_time((format_info.get("tags") or {}).get("creation_time"))
    if creation_ts <= 0:
        creation_ts = path.stat().st_mtime

    return MediaAsset(
        path=path,
        media_type=media_type,
        duration=max(duration, 0.0),
        width=width,
        height=height,
        has_audio=has_audio_stream,
        creation_ts=creation_ts,
    )


def _is_image_path(path: Path) -> bool:
    return path.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def collect_assets(inputs: list[Path], image_default_duration: float = 3.0) -> list[MediaAsset]:
    assets: list[MediaAsset] = []
    for path in inputs:
        if path.is_dir():
            for child in sorted(path.iterdir()):
                if child.is_file():
                    assets.append(probe_media(child, image_default_duration=image_default_duration))
        elif path.is_file():
            assets.append(probe_media(path, image_default_duration=image_default_duration))

    return sorted([a for a in assets if a.media_type != "unknown"], key=lambda a: a.creation_ts)
