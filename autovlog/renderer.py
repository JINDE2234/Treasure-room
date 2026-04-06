from __future__ import annotations

import shlex
import subprocess
from pathlib import Path

from autovlog.models import Segment, VideoPlan


def render_video(
    plan: VideoPlan,
    output_path: Path,
    workdir: Path,
    add_subtitles: bool = False,
) -> Path:
    workdir.mkdir(parents=True, exist_ok=True)
    clip_files: list[Path] = []
    for index, segment in enumerate(plan.segments, start=1):
        clip_path = workdir / f"{plan.output_type}_clip_{index:03d}.mp4"
        _render_segment(segment, clip_path, plan.resolution)
        clip_files.append(clip_path)

    if not clip_files:
        raise RuntimeError(f"No clips generated for {plan.output_type}")

    concat_list = workdir / f"{plan.output_type}_concat.txt"
    concat_content = "".join(f"file '{p.as_posix()}'\n" for p in clip_files)
    concat_list.write_text(concat_content, encoding="utf-8")

    _run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-shortest",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(output_path),
        ]
    )

    if add_subtitles:
        srt_path = workdir / "vlog.srt"
        _write_srt(plan.segments, srt_path)
        subtitled_output = output_path.with_name(f"{output_path.stem}_subtitled{output_path.suffix}")
        _run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(output_path),
                "-vf",
                f"subtitles={_escape_subtitle_path(srt_path)}",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "copy",
                str(subtitled_output),
            ]
        )
        plan.subtitle_path = srt_path
        return subtitled_output

    return output_path


def apply_bgm(
    video_path: Path,
    bgm_path: Path,
    output_path: Path,
    bgm_volume: float = 0.25,
) -> Path:
    """Overlay BGM as final audio track."""
    if not video_path.exists():
        raise FileNotFoundError(video_path)
    if not bgm_path.exists():
        raise FileNotFoundError(bgm_path)

    mix_filter = f"[1:a]volume={bgm_volume}[aout]"
    _run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-stream_loop",
            "-1",
            "-i",
            str(bgm_path),
            "-filter_complex",
            mix_filter,
            "-map",
            "0:v:0",
            "-map",
            "[aout]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(output_path),
        ]
    )
    return output_path


def _render_segment(segment: Segment, output_path: Path, resolution: tuple[int, int]) -> None:
    width, height = resolution
    filter_chain = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
    )

    if segment.media_type == "video":
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            f"{segment.start:.3f}",
            "-i",
            str(segment.source),
            "-t",
            f"{segment.duration:.3f}",
            "-vf",
            filter_chain,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(output_path),
        ]
    else:
        cmd = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(segment.source),
            "-t",
            f"{segment.duration:.3f}",
            "-vf",
            filter_chain,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(output_path),
        ]
    _run(cmd)


def _write_srt(segments: list[Segment], srt_path: Path) -> None:
    lines: list[str] = []
    cursor = 0.0
    for idx, seg in enumerate(segments, start=1):
        start = _fmt_srt_ts(cursor)
        end = _fmt_srt_ts(cursor + seg.duration)
        lines.extend([str(idx), f"{start} --> {end}", seg.caption, ""])
        cursor += seg.duration
    srt_path.write_text("\n".join(lines), encoding="utf-8")


def _fmt_srt_ts(seconds: float) -> str:
    millis = int(round(max(seconds, 0.0) * 1000))
    hours = millis // 3_600_000
    millis %= 3_600_000
    minutes = millis // 60_000
    millis %= 60_000
    secs = millis // 1000
    ms = millis % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _run(cmd: list[str]) -> None:
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        quoted = " ".join(shlex.quote(c) for c in cmd)
        raise RuntimeError(f"Command failed: {quoted}\n{completed.stderr}")


def _escape_subtitle_path(path: Path) -> str:
    # ffmpeg subtitle path escaping for special chars.
    return str(path).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
