from __future__ import annotations

from dataclasses import dataclass

from vlogforge.analyze import MediaProbe


@dataclass
class GenerationPlan:
    can_vlog: bool
    can_short: bool
    total_duration_sec: float
    clip_count: int
    reason_vlog: str
    reason_short: str


def plan_generation(
    clips: list[MediaProbe],
    *,
    vlog_min_total_sec: float = 45.0,
    vlog_min_clips: int = 2,
    short_min_total_sec: float = 8.0,
    short_min_clips: int = 1,
) -> GenerationPlan:
    videos = [c for c in clips if c.kind == "video"]
    images = [c for c in clips if c.kind == "image"]
    audios = [c for c in clips if c.kind == "audio"]
    # Vlog uses video + images (images become holds); pure audio is weak for vlog visual
    visual_units = len(videos) + len(images)
    total = sum(c.duration_sec for c in clips)

    usable_short_units = len(videos) + len(images) + len(audios)
    can_short = total >= short_min_total_sec and usable_short_units >= short_min_clips
    reason_short = ""
    if not can_short:
        if total < short_min_total_sec:
            reason_short = f"总时长不足（需 ≥ {short_min_total_sec}s）"
        elif usable_short_units < short_min_clips:
            reason_short = "缺少可用素材（视频、图片或音频）"

    can_vlog = (
        total >= vlog_min_total_sec
        and visual_units >= vlog_min_clips
        and len(videos) + len(images) > 0
    )
    reason_vlog = ""
    if not can_vlog:
        if visual_units < vlog_min_clips:
            reason_vlog = f"画面片段过少（需 ≥ {vlog_min_clips} 个视频或图片）"
        elif total < vlog_min_total_sec:
            reason_vlog = f"总时长偏短，更适合短视频（vlog 建议 ≥ {vlog_min_total_sec}s）"
        else:
            reason_vlog = "当前素材组合不适合生成叙事型 vlog"

    if audios and not videos and not images:
        can_vlog = False
        reason_vlog = "仅有音频，无法生成带画面的 vlog"

    return GenerationPlan(
        can_vlog=can_vlog,
        can_short=can_short,
        total_duration_sec=total,
        clip_count=len(clips),
        reason_vlog=reason_vlog,
        reason_short=reason_short,
    )
