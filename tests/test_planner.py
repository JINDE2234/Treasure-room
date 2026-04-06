from pathlib import Path

from autovlog.models import MediaAsset
from autovlog.planner import (
    SHORT_MAX_DURATION,
    SHORT_MIN_DURATION,
    build_short_plan,
    build_vlog_plan,
    evaluate_capability,
)


def make_video_asset(name: str, duration: float, ts: float) -> MediaAsset:
    return MediaAsset(
        path=Path(name),
        media_type="video",
        duration=duration,
        width=1920,
        height=1080,
        has_audio=True,
        creation_ts=ts,
    )


def test_decision_can_build_both() -> None:
    assets = [
        make_video_asset("a.mp4", 18, 1),
        make_video_asset("b.mp4", 15, 2),
        make_video_asset("c.mp4", 16, 3),
        make_video_asset("d.mp4", 22, 4),
    ]
    decision = evaluate_capability(assets)
    assert decision.can_make_short
    assert decision.can_make_vlog


def test_short_duration_bounds() -> None:
    assets = [make_video_asset(f"v{i}.mp4", 12, i) for i in range(1, 8)]
    plan = build_short_plan(assets)
    assert SHORT_MIN_DURATION <= plan.total_duration <= SHORT_MAX_DURATION
    assert len(plan.segments) >= 1


def test_vlog_uses_chronological_assets() -> None:
    assets = [
        make_video_asset("late.mp4", 20, 20),
        make_video_asset("early.mp4", 20, 1),
        make_video_asset("mid.mp4", 20, 10),
        make_video_asset("last.mp4", 20, 30),
    ]
    ordered = sorted(assets, key=lambda x: x.creation_ts)
    plan = build_vlog_plan(ordered)
    assert [seg.source.name for seg in plan.segments] == [
        "early.mp4",
        "mid.mp4",
        "late.mp4",
        "last.mp4",
    ]
