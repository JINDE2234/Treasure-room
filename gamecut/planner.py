from __future__ import annotations

from gamecut.detectors.base import CutDetector
from gamecut.ffmpeg_util import ffprobe_duration
from gamecut.models import EditPlan, TimeRange


def _merge_ranges(ranges: list[TimeRange]) -> list[TimeRange]:
    if not ranges:
        return []
    sorted_r = sorted(ranges, key=lambda x: (x.start_sec, x.end_sec))
    merged: list[TimeRange] = [sorted_r[0]]
    for cur in sorted_r[1:]:
        last = merged[-1]
        if cur.start_sec <= last.end_sec:
            merged[-1] = TimeRange(
                start_sec=last.start_sec,
                end_sec=max(last.end_sec, cur.end_sec),
            )
        else:
            merged.append(cur)
    return merged


def invert_remove_to_keep(
    duration_sec: float, remove: list[TimeRange]
) -> list[TimeRange]:
    merged = _merge_ranges(remove)
    keep: list[TimeRange] = []
    t = 0.0
    for r in merged:
        if r.start_sec > t:
            keep.append(TimeRange(start_sec=t, end_sec=min(r.start_sec, duration_sec)))
        t = max(t, r.end_sec)
    if t < duration_sec:
        keep.append(TimeRange(start_sec=t, end_sec=duration_sec))
    return [k for k in keep if k.duration() > 1e-3]


def build_plan(source_path: str, detectors: list[CutDetector]) -> EditPlan:
    duration = ffprobe_duration(source_path)
    remove: list[TimeRange] = []
    for d in detectors:
        remove.extend(d.detect_remove(source_path, duration))
    keep = invert_remove_to_keep(duration, remove)
    return EditPlan(source_path=source_path, keep=keep, duration_sec=duration)
