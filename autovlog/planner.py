from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from autovlog.models import BuildDecision, MediaAsset, Segment, VideoPlan

SHORT_MIN_DURATION = 15.0
SHORT_MAX_DURATION = 60.0
VLOG_MIN_DURATION = 60.0


@dataclass(slots=True)
class PlanConfig:
    vlog_clip_max: float = 8.0
    vlog_image_duration: float = 4.0
    short_clip_min: float = 1.0
    short_clip_max: float = 2.8
    short_target: float = 30.0


def evaluate_capability(assets: list[MediaAsset]) -> BuildDecision:
    visual_assets = [a for a in assets if a.is_visual]
    video_count = sum(1 for a in visual_assets if a.media_type == "video")
    image_count = sum(1 for a in visual_assets if a.media_type == "image")
    total_visual_duration = sum(a.duration for a in visual_assets)

    reasons: list[str] = []
    can_make_short = len(visual_assets) >= 2 and total_visual_duration >= 8
    if not can_make_short:
        reasons.append("素材不足以生成15秒以上短视频（至少2个可视素材，建议总时长>=8秒）。")

    # Vlog favors richer, chronological narrative material.
    can_make_vlog = len(visual_assets) >= 4 and total_visual_duration >= VLOG_MIN_DURATION
    if not can_make_vlog:
        reasons.append("素材不足以生成vlog（建议至少4个可视素材且总时长>=60秒）。")

    if video_count == 0 and image_count > 0:
        reasons.append("当前素材以图片为主，叙事性vlog效果可能受限。")

    return BuildDecision(
        can_make_vlog=can_make_vlog,
        can_make_short=can_make_short,
        reasons=reasons,
    )


def select_resolution(assets: list[MediaAsset], output_type: str) -> tuple[int, int]:
    visual = [a for a in assets if a.is_visual and a.width > 0 and a.height > 0]
    if not visual:
        return (1080, 1920) if output_type == "short" else (1920, 1080)

    vertical = sum(1 for a in visual if a.height >= a.width)
    horizontal = len(visual) - vertical
    if output_type == "short":
        # Bias to vertical for platform short videos.
        if vertical >= horizontal:
            return (1080, 1920)
        return (1920, 1080)

    if horizontal >= vertical:
        return (1920, 1080)
    return (1080, 1920)


def build_vlog_plan(assets: list[MediaAsset], config: PlanConfig | None = None) -> VideoPlan:
    cfg = config or PlanConfig()
    visuals = [a for a in assets if a.is_visual]
    segments: list[Segment] = []

    for index, asset in enumerate(visuals, start=1):
        if asset.media_type == "video":
            duration = min(max(asset.duration, 1.2), cfg.vlog_clip_max)
            start = 0.0 if asset.duration <= duration else (asset.duration - duration) * 0.15
        else:
            duration = cfg.vlog_image_duration
            start = 0.0

        caption = f"片段 {index}: {asset.path.stem.replace('_', ' ').replace('-', ' ')}"
        segments.append(
            Segment(
                source=asset.path,
                start=start,
                duration=duration,
                caption=caption,
                media_type=asset.media_type,
            )
        )

    total = sum(s.duration for s in segments)
    return VideoPlan(
        output_type="vlog",
        total_duration=total,
        segments=segments,
        resolution=select_resolution(assets, "vlog"),
    )


def build_short_plan(assets: list[MediaAsset], config: PlanConfig | None = None) -> VideoPlan:
    cfg = config or PlanConfig()
    visuals = [a for a in assets if a.is_visual]
    ranked = sorted(visuals, key=_short_score, reverse=True)

    segments: list[Segment] = []
    current_total = 0.0
    pointer = 0
    target = min(max(cfg.short_target, SHORT_MIN_DURATION), SHORT_MAX_DURATION)

    while current_total < target and ranked:
        asset = ranked[pointer % len(ranked)]
        pointer += 1

        if asset.media_type == "video":
            proposed = min(max(asset.duration * 0.35, cfg.short_clip_min), cfg.short_clip_max)
            clip_duration = min(proposed, asset.duration)
            start = _novel_short_start(asset.duration, clip_duration, pointer)
        else:
            clip_duration = min(2.2, max(cfg.short_clip_min, cfg.short_clip_min + 0.3))
            start = 0.0

        if current_total + clip_duration > SHORT_MAX_DURATION:
            break

        caption = f"高能片段 {len(segments) + 1}"
        segments.append(
            Segment(
                source=asset.path,
                start=start,
                duration=clip_duration,
                caption=caption,
                media_type=asset.media_type,
            )
        )
        current_total += clip_duration

        if current_total >= SHORT_MIN_DURATION and len(segments) >= 6:
            break

    return VideoPlan(
        output_type="short",
        total_duration=current_total,
        segments=segments,
        resolution=select_resolution(assets, "short"),
    )


def _short_score(asset: MediaAsset) -> float:
    base = 0.0
    if asset.media_type == "video":
        base += 8.0
    else:
        base += 4.0
    base += min(asset.duration, 12.0) * 0.2
    if asset.width > 0 and asset.height > 0:
        base += min(asset.width, 2160) * 0.0005
    if asset.height > asset.width:
        base += 0.6
    return base


def _novel_short_start(total_duration: float, clip_duration: float, index_seed: int) -> float:
    if total_duration <= clip_duration:
        return 0.0
    normalized = (index_seed * 0.173) % 1.0
    return max((total_duration - clip_duration) * normalized, 0.0)

