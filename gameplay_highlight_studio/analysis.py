from __future__ import annotations

from dataclasses import dataclass
import math

from gameplay_highlight_studio.config import HighlightConfig
from gameplay_highlight_studio.media import VideoInfo, extract_audio_scores, extract_motion_scores


@dataclass(slots=True)
class TimelineAnalysis:
    window_seconds: float
    duration: float
    audio_scores: list[float]
    motion_scores: list[float]
    combined_scores: list[float]
    threshold: float


def percentile(values: list[float], ratio: float) -> float:
    if not values:
        return 0.0

    ordered = sorted(values)
    if ratio <= 0:
        return ordered[0]
    if ratio >= 1:
        return ordered[-1]

    position = (len(ordered) - 1) * ratio
    lower_index = int(position)
    upper_index = min(len(ordered) - 1, lower_index + 1)
    fraction = position - lower_index
    return ordered[lower_index] + (ordered[upper_index] - ordered[lower_index]) * fraction


def normalize_scores(values: list[float]) -> list[float]:
    if not values:
        return []

    floor = percentile(values, 0.5)
    ceiling = percentile(values, 0.95)

    if ceiling <= floor:
        minimum = min(values)
        maximum = max(values)
        if maximum <= minimum:
            return [0.0] * len(values)
        return [(value - minimum) / (maximum - minimum) for value in values]

    normalized = []
    for value in values:
        score = (value - floor) / (ceiling - floor)
        normalized.append(max(0.0, min(1.0, score)))
    return normalized


def _pad_scores(values: list[float], size: int) -> list[float]:
    if len(values) >= size:
        return values[:size]
    return values + [0.0] * (size - len(values))


def analyze_video(video_info: VideoInfo, config: HighlightConfig) -> TimelineAnalysis:
    total_windows = max(1, math.ceil(video_info.duration / config.analysis_window_seconds))

    if video_info.has_audio:
        audio_scores = extract_audio_scores(
            video_info.path,
            sample_rate=config.audio_sample_rate,
            window_seconds=config.analysis_window_seconds,
        )
    else:
        audio_scores = []

    motion_scores = extract_motion_scores(
        video_info.path,
        source_width=video_info.width,
        source_height=video_info.height,
        analysis_width=config.analysis_width,
        analysis_fps=config.analysis_fps,
        window_seconds=config.analysis_window_seconds,
        total_windows=total_windows,
    )

    audio_scores = _pad_scores(audio_scores, total_windows)
    motion_scores = _pad_scores(motion_scores, total_windows)

    normalized_audio = normalize_scores(audio_scores)
    normalized_motion = normalize_scores(motion_scores)

    has_audio_signal = any(score > 0 for score in normalized_audio)
    has_motion_signal = any(score > 0 for score in normalized_motion)

    if has_audio_signal and has_motion_signal:
        audio_weight = config.audio_weight
        motion_weight = config.motion_weight
    elif has_audio_signal:
        audio_weight = 1.0
        motion_weight = 0.0
    elif has_motion_signal:
        audio_weight = 0.0
        motion_weight = 1.0
    else:
        audio_weight = 0.5
        motion_weight = 0.5

    combined_scores = [
        (audio_weight * audio_score) + (motion_weight * motion_score)
        for audio_score, motion_score in zip(normalized_audio, normalized_motion, strict=True)
    ]
    threshold = max(config.score_threshold, percentile(combined_scores, config.detection_percentile))

    return TimelineAnalysis(
        window_seconds=config.analysis_window_seconds,
        duration=video_info.duration,
        audio_scores=normalized_audio,
        motion_scores=normalized_motion,
        combined_scores=combined_scores,
        threshold=threshold,
    )
