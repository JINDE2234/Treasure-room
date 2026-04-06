from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class Segment:
    start: float
    end: float
    score: float
    peak_time: float

    @property
    def duration(self) -> float:
        return self.end - self.start


def _active_ranges(scores: list[float], threshold: float) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    range_start: int | None = None

    for index, score in enumerate(scores):
        if score >= threshold and range_start is None:
            range_start = index
        elif score < threshold and range_start is not None:
            ranges.append((range_start, index - 1))
            range_start = None

    if range_start is not None:
        ranges.append((range_start, len(scores) - 1))

    return ranges


def _build_segment(
    scores: list[float],
    range_start: int,
    range_end: int,
    *,
    window_seconds: float,
    duration: float,
    padding: float,
) -> Segment:
    window_scores = scores[range_start : range_end + 1]
    peak_offset = max(range(len(window_scores)), key=window_scores.__getitem__)
    peak_index = range_start + peak_offset
    peak_time = min(duration, (peak_index + 0.5) * window_seconds)
    start = max(0.0, (range_start * window_seconds) - padding)
    end = min(duration, ((range_end + 1) * window_seconds) + padding)
    return Segment(start=start, end=end, score=max(window_scores), peak_time=peak_time)


def _merge_close_segments(segments: list[Segment], merge_gap: float) -> list[Segment]:
    if not segments:
        return []

    merged: list[Segment] = [segments[0]]
    for segment in segments[1:]:
        current = merged[-1]
        if segment.start - current.end <= merge_gap:
            current.end = max(current.end, segment.end)
            if segment.score >= current.score:
                current.score = segment.score
                current.peak_time = segment.peak_time
        else:
            merged.append(segment)

    return merged


def _fit_segment(segment: Segment, *, duration: float, min_clip: float, max_clip: float) -> Segment:
    if segment.duration < min_clip:
        target = min(duration, min_clip)
        start = max(0.0, segment.peak_time - (target / 2))
        end = min(duration, start + target)
        start = max(0.0, end - target)
        segment.start = start
        segment.end = end

    if segment.duration > max_clip:
        target = min(duration, max_clip)
        start = max(0.0, segment.peak_time - (target / 2))
        end = min(duration, start + target)
        start = max(0.0, end - target)
        segment.start = start
        segment.end = end

    return segment


def build_segments(
    scores: list[float],
    *,
    window_seconds: float,
    duration: float,
    threshold: float,
    padding: float,
    min_clip: float,
    max_clip: float,
    merge_gap: float,
    max_clips: int,
) -> list[Segment]:
    if not scores:
        return []

    active_ranges = _active_ranges(scores, threshold)
    if not active_ranges:
        strongest_index = max(range(len(scores)), key=scores.__getitem__)
        active_ranges = [(strongest_index, strongest_index)]

    segments = [
        _build_segment(
            scores,
            range_start,
            range_end,
            window_seconds=window_seconds,
            duration=duration,
            padding=padding,
        )
        for range_start, range_end in active_ranges
    ]
    segments.sort(key=lambda segment: segment.start)
    segments = _merge_close_segments(segments, merge_gap)
    segments = [
        _fit_segment(
            segment,
            duration=duration,
            min_clip=min_clip,
            max_clip=max_clip,
        )
        for segment in segments
    ]
    segments.sort(key=lambda segment: segment.start)
    segments = _merge_close_segments(segments, 0.0)

    segments.sort(key=lambda segment: segment.score, reverse=True)
    limited_segments = segments[:max_clips]
    limited_segments.sort(key=lambda segment: segment.start)
    return limited_segments
