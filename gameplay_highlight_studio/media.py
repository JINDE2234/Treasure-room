from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import array
import json
import math
import subprocess
import tempfile


@dataclass(slots=True)
class VideoInfo:
    path: Path
    duration: float
    width: int
    height: int
    has_audio: bool


def probe_video(path: str | Path) -> VideoInfo:
    video_path = Path(path)
    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
        str(video_path),
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    payload = json.loads(result.stdout)

    streams = payload.get("streams", [])
    video_stream = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    if video_stream is None:
        raise ValueError(f"No video stream found in {video_path}")

    duration = float(video_stream.get("duration") or payload.get("format", {}).get("duration") or 0.0)
    return VideoInfo(
        path=video_path,
        duration=duration,
        width=int(video_stream.get("width") or 0),
        height=int(video_stream.get("height") or 0),
        has_audio=any(stream.get("codec_type") == "audio" for stream in streams),
    )


def extract_audio_scores(
    path: str | Path,
    *,
    sample_rate: int,
    window_seconds: float,
) -> list[float]:
    window_samples = max(1, int(sample_rate * window_seconds))
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-f",
        "s16le",
        "-",
    ]

    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert process.stdout is not None
    assert process.stderr is not None

    scores: list[float] = []
    leftover = b""
    running_sum = 0
    running_count = 0

    while True:
        chunk = process.stdout.read(65536)
        if not chunk:
            break

        chunk = leftover + chunk
        usable_length = len(chunk) - (len(chunk) % 2)
        leftover = chunk[usable_length:]

        samples = array.array("h")
        samples.frombytes(chunk[:usable_length])

        for sample in samples:
            running_sum += sample * sample
            running_count += 1
            if running_count == window_samples:
                rms = math.sqrt(running_sum / running_count) / 32768.0
                scores.append(rms)
                running_sum = 0
                running_count = 0

    if running_count:
        rms = math.sqrt(running_sum / running_count) / 32768.0
        scores.append(rms)

    stderr_output = process.stderr.read().decode("utf-8", errors="replace")
    return_code = process.wait()
    if return_code != 0:
        raise RuntimeError(stderr_output.strip() or "ffmpeg audio analysis failed")

    return scores


def extract_motion_scores(
    path: str | Path,
    *,
    source_width: int,
    source_height: int,
    analysis_width: int,
    analysis_fps: float,
    window_seconds: float,
    total_windows: int,
) -> list[float]:
    if source_width <= 0 or source_height <= 0:
        return [0.0] * total_windows

    scaled_height = max(1, round(source_height * analysis_width / source_width))
    frame_size = analysis_width * scaled_height
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        str(path),
        "-vf",
        (
            f"fps={analysis_fps},"
            f"scale={analysis_width}:{scaled_height}:flags=fast_bilinear,"
            "format=gray"
        ),
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "-",
    ]

    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert process.stdout is not None
    assert process.stderr is not None

    buckets: list[list[float]] = [[] for _ in range(total_windows)]
    previous_frame: bytes | None = None
    frame_index = 0

    while True:
        frame = process.stdout.read(frame_size)
        if len(frame) != frame_size:
            break

        frame_index += 1
        if previous_frame is not None:
            diff = sum(abs(left - right) for left, right in zip(previous_frame, frame))
            normalized_diff = diff / (255 * frame_size)
            timestamp = (frame_index - 1) / analysis_fps
            bucket_index = min(int(timestamp // window_seconds), total_windows - 1)
            buckets[bucket_index].append(normalized_diff)

        previous_frame = frame

    stderr_output = process.stderr.read().decode("utf-8", errors="replace")
    return_code = process.wait()
    if return_code != 0:
        raise RuntimeError(stderr_output.strip() or "ffmpeg motion analysis failed")

    return [
        sum(bucket) / len(bucket) if bucket else 0.0
        for bucket in buckets
    ]


def render_clip(
    input_path: str | Path,
    output_path: str | Path,
    *,
    start_seconds: float,
    end_seconds: float,
    has_audio: bool,
    video_codec: str,
    audio_codec: str,
    preset: str,
    crf: int,
) -> None:
    duration = max(0.1, end_seconds - start_seconds)
    command = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-ss",
        f"{start_seconds:.3f}",
        "-i",
        str(input_path),
        "-t",
        f"{duration:.3f}",
        "-c:v",
        video_codec,
        "-preset",
        preset,
        "-crf",
        str(crf),
    ]

    if has_audio:
        command.extend(["-c:a", audio_codec])
    else:
        command.append("-an")

    command.extend(["-movflags", "+faststart", str(output_path)])
    subprocess.run(command, check=True)


def build_highlight_reel(
    clip_paths: list[Path],
    output_path: str | Path,
    *,
    has_audio: bool,
    video_codec: str,
    audio_codec: str,
    preset: str,
    crf: int,
) -> None:
    if not clip_paths:
        return

    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt") as handle:
        concat_file = Path(handle.name)
        for clip_path in clip_paths:
            escaped_path = str(clip_path.resolve()).replace("'", r"'\''")
            handle.write(f"file '{escaped_path}'\n")

    try:
        command = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-c:v",
            video_codec,
            "-preset",
            preset,
            "-crf",
            str(crf),
            "-movflags",
            "+faststart",
        ]
        if has_audio:
            command.extend(["-c:a", audio_codec])
        else:
            command.append("-an")
        command.append(str(output_path))
        subprocess.run(command, check=True)
    finally:
        concat_file.unlink(missing_ok=True)
