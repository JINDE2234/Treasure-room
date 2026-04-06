from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from vlogforge.timeline import TimelineSegment


def _esc_sub_path(p: Path) -> str:
    # ffmpeg subtitles filter path escaping on Unix
    s = str(p.resolve())
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        err = (proc.stderr or "").strip()
        raise RuntimeError(f"ffmpeg 失败: {' '.join(cmd)}\n{err}")


def _media_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out or 0.0)


def _normalize_segment(
    seg: TimelineSegment,
    out_v: Path,
    out_a: Path,
    size: tuple[int, int],
) -> None:
    w, h = size
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30"
    )
    dur = seg.duration
    src = seg.source

    if src.kind == "image":
        _run(
            [
                "ffmpeg",
                "-y",
                "-loop",
                "1",
                "-t",
                f"{dur:.3f}",
                "-i",
                str(src.path),
                "-vf",
                vf,
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-an",
                str(out_v),
            ]
        )
        _run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"anullsrc=r=48000:cl=stereo",
                "-t",
                f"{dur:.3f}",
                "-c:a",
                "pcm_s16le",
                str(out_a),
            ]
        )
        return

    # video or audio-only (treat audio as black video for safety — should not appear in visual timeline)
    if src.kind == "audio":
        _run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c=black:s={w}x{h}:r=30",
                "-t",
                f"{dur:.3f}",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(out_v),
            ]
        )
        _run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{seg.start_in_source:.3f}",
                "-t",
                f"{dur:.3f}",
                "-i",
                str(src.path),
                "-vn",
                "-ac",
                "2",
                "-ar",
                "48000",
                "-c:a",
                "pcm_s16le",
                str(out_a),
            ]
        )
        return

    # video
    _run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            f"{seg.start_in_source:.3f}",
            "-t",
            f"{dur:.3f}",
            "-i",
            str(src.path),
            "-vf",
            vf,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-an",
            str(out_v),
        ]
    )
    if src.has_audio_stream:
        _run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{seg.start_in_source:.3f}",
                "-t",
                f"{dur:.3f}",
                "-i",
                str(src.path),
                "-vn",
                "-ac",
                "2",
                "-ar",
                "48000",
                "-c:a",
                "pcm_s16le",
                str(out_a),
            ]
        )
    else:
        _run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=48000:cl=stereo",
                "-t",
                f"{dur:.3f}",
                "-c:a",
                "pcm_s16le",
                str(out_a),
            ]
        )


def _concat_files(list_path: Path, paths: list[Path], out: Path, *, copy: bool) -> None:
    list_path.write_text("".join(f"file '{p}'\n" for p in paths), encoding="utf-8")
    cmd = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path)]
    if copy:
        cmd += ["-c", "copy", str(out)]
    else:
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(out)]
    _run(cmd)


def render_timeline(
    segments: list[TimelineSegment],
    out_mp4: Path,
    *,
    bgm: Path | None = None,
    srt_path: Path | None = None,
    size: tuple[int, int] = (1280, 720),
    bgm_volume: float = 0.22,
    voice_gain: float = 1.0,
    mute_source_audio: bool = False,
) -> None:
    if not segments:
        raise ValueError("没有可渲染的时间段")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="vlogforge_") as tmp:
        tdir = Path(tmp)
        v_parts: list[Path] = []
        a_parts: list[Path] = []
        for i, seg in enumerate(segments):
            pv = tdir / f"v_{i:04d}.mp4"
            pa = tdir / f"a_{i:04d}.wav"
            _normalize_segment(seg, pv, pa, size)
            v_parts.append(pv)
            a_parts.append(pa)

        v_list = tdir / "vlist.txt"
        a_list = tdir / "alist.txt"
        v_cat = tdir / "video_cat.mp4"
        a_cat = tdir / "audio_cat.wav"
        _concat_files(v_list, v_parts, v_cat, copy=True)
        _concat_files(a_list, a_parts, a_cat, copy=False)

        vf_main = []
        if srt_path and srt_path.exists():
            vf_main.append(
                "subtitles=" + _esc_sub_path(srt_path) + ":force_style='FontSize=26,Outline=2,Shadow=1'"
            )

        if mute_source_audio:
            dur_v = _media_duration(v_cat)
            a_silent = tdir / "audio_silent.wav"
            _run(
                [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=r=48000:cl=stereo",
                    "-t",
                    f"{dur_v:.3f}",
                    "-c:a",
                    "pcm_s16le",
                    str(a_silent),
                ]
            )
            a_cat = a_silent

        v_eff = voice_gain if not mute_source_audio else 0.0

        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(v_cat),
            "-i",
            str(a_cat),
        ]
        if bgm and bgm.exists():
            cmd += ["-stream_loop", "-1", "-i", str(bgm)]
            fc = (
                f"[1:a]volume={v_eff}[va];"
                f"[2:a]volume={bgm_volume}[ba];"
                f"[va][ba]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            )
            cmd += ["-filter_complex", fc, "-map", "0:v", "-map", "[aout]"]
        else:
            fc = f"[1:a]volume={v_eff}[aout]"
            cmd += ["-filter_complex", fc, "-map", "0:v", "-map", "[aout]"]

        if vf_main:
            cmd += ["-vf", ",".join(vf_main)]
        cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out_mp4)]
        _run(cmd)
