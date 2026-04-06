from __future__ import annotations

from pathlib import Path

from vlogforge.timeline import TimelineSegment


def _fmt_ts(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds - h * 3600 - m * 60
    whole, frac = divmod(s, 1.0)
    return f"{h:02d}:{m:02d}:{int(whole):02d},{int(round(frac * 1000)):03d}"


def segments_to_srt(segments: list[TimelineSegment], out_path: Path, *, lang_zh: bool = True) -> None:
    """One subtitle card per segment (chronological vlog style)."""
    t = 0.0
    lines: list[str] = []
    for i, seg in enumerate(segments, start=1):
        start = t
        end = t + seg.duration
        label = seg.source.path.stem.replace("_", " ")
        if lang_zh:
            body = f"「{label}」"
        else:
            body = label
        lines.append(str(i))
        lines.append(f"{_fmt_ts(start)} --> {_fmt_ts(end)}")
        lines.append(body)
        lines.append("")
        t = end
    out_path.write_text("\n".join(lines), encoding="utf-8")
