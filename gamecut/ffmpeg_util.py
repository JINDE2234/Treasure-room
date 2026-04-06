from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path


class FFmpegError(RuntimeError):
    pass


def require_ffmpeg() -> None:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise FFmpegError(
            "需要系统已安装 ffmpeg 与 ffprobe，并可在 PATH 中调用。"
        )


def ffprobe_duration(path: str | Path) -> float:
    require_ffmpeg()
    p = Path(path)
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(p),
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(out.stdout)
    d = data.get("format", {}).get("duration")
    if d is None:
        raise FFmpegError(f"无法读取时长: {p}")
    return float(d)


_SILENCE_START = re.compile(
    r"silence_start:\s*([0-9.]+)"
)
_SILENCE_END = re.compile(
    r"silence_end:\s*([0-9.]+)"
)


def detect_silence_intervals(
    path: str | Path,
    noise_db: float = -35.0,
    min_duration: float = 1.0,
) -> list[tuple[float, float]]:
    """Return list of (start, end) silent regions using silencedetect."""
    require_ffmpeg()
    p = Path(path)
    # silencedetect prints to stderr
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-i",
        str(p),
        "-af",
        f"silencedetect=noise={noise_db}dB:d={min_duration}",
        "-f",
        "null",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    err = proc.stderr or ""
    intervals: list[tuple[float, float]] = []
    pending_start: float | None = None
    for line in err.splitlines():
        m = _SILENCE_START.search(line)
        if m:
            pending_start = float(m.group(1))
            continue
        m = _SILENCE_END.search(line)
        if m and pending_start is not None:
            end = float(m.group(1))
            intervals.append((pending_start, end))
            pending_start = None
    return intervals


def build_trim_concat_filter(keep: list[tuple[float, float]]) -> str:
    """Build filter_complex for video and audio: trim+concat each keep range."""
    if not keep:
        raise FFmpegError("没有可保留的片段")
    v_parts: list[str] = []
    a_parts: list[str] = []
    concat_in: list[str] = []
    for i, (start, end) in enumerate(keep):
        if end <= start:
            continue
        v_parts.append(
            f"[0:v]trim=start={start}:end={end},setpts=PTS-STARTPTS[v{i}];"
        )
        a_parts.append(
            f"[0:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS[a{i}];"
        )
        concat_in.extend([f"[v{i}]", f"[a{i}]"])
    n = len(concat_in) // 2
    if n == 0:
        raise FFmpegError("没有有效的保留区间")
    tail = "".join(concat_in)
    graph = "".join(v_parts) + "".join(a_parts)
    graph += f"{tail}concat=n={n}:v=1:a=1[outv][outa]"
    return graph


def run_ffmpeg_filter_complex(
    input_path: str | Path,
    filter_complex: str,
    output_path: str | Path,
    video_codec: str = "libx264",
    audio_codec: str = "aac",
    preset: str = "fast",
    crf: int = 20,
) -> None:
    require_ffmpeg()
    inp = Path(input_path)
    outp = Path(output_path)
    outp.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-i",
        str(inp),
        "-filter_complex",
        filter_complex,
        "-map",
        "[outv]",
        "-map",
        "[outa]",
        "-c:v",
        video_codec,
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-c:a",
        audio_codec,
        "-b:a",
        "192k",
        str(outp),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise FFmpegError(
            f"ffmpeg 失败 (code {proc.returncode}):\n{proc.stderr[-4000:]}"
        )
