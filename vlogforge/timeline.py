from __future__ import annotations

from dataclasses import dataclass

from vlogforge.analyze import MediaProbe


@dataclass
class TimelineSegment:
    source: MediaProbe
    start_in_source: float
    duration: float


def sort_chronological(clips: list[MediaProbe]) -> list[MediaProbe]:
    return sorted(clips, key=lambda c: (c.creation_ts or 0.0, str(c.path)))


def build_vlog_segments(clips: list[MediaProbe]) -> list[TimelineSegment]:
    ordered = [c for c in sort_chronological(clips) if c.kind in ("video", "image")]
    segs: list[TimelineSegment] = []
    for c in ordered:
        segs.append(TimelineSegment(source=c, start_in_source=0.0, duration=c.duration_sec))
    return segs


def build_short_segments(
    clips: list[MediaProbe],
    target_duration: float,
    *,
    min_seg: float = 0.35,
    max_seg: float = 1.8,
) -> list[TimelineSegment]:
    """Punchy short-form edit: prefer motion-heavy / varied clips, random-ish beat cuts within bounds."""
    import random

    visual = [c for c in clips if c.kind in ("video", "image")]
    if not visual:
        audios = [c for c in clips if c.kind == "audio"]
        if not audios:
            return []
        visual = audios

    rng = random.Random(42)
    pool = visual[:]
    rng.shuffle(pool)

    segments: list[TimelineSegment] = []
    remaining = target_duration
    idx = 0
    while remaining > 1e-3 and pool:
        c = pool[idx % len(pool)]
        idx += 1
        cap = min(c.duration_sec, max_seg, remaining)
        if cap < min_seg and remaining >= min_seg:
            continue
        use = max(min_seg, min(cap, max_seg))
        if use > c.duration_sec:
            use = c.duration_sec
        # Jump-cut: start at random offset for variety (still within source)
        start_max = max(0.0, c.duration_sec - use)
        start = rng.uniform(0.0, start_max) if start_max > 0 else 0.0
        segments.append(TimelineSegment(source=c, start_in_source=start, duration=min(use, remaining)))
        remaining -= min(use, remaining)
        if rng.random() < 0.25:
            rng.shuffle(pool)

    if not segments and visual:
        c = visual[0]
        segments.append(
            TimelineSegment(
                source=c,
                start_in_source=0.0,
                duration=min(target_duration, c.duration_sec),
            )
        )
    return segments
