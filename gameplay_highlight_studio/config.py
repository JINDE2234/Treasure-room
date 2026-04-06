from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import tomllib


@dataclass(slots=True)
class HighlightConfig:
    analysis_fps: float = 2.0
    analysis_width: int = 160
    analysis_window_seconds: float = 1.0
    audio_sample_rate: int = 16000
    audio_weight: float = 0.55
    motion_weight: float = 0.45
    score_threshold: float = 0.58
    detection_percentile: float = 0.82
    clip_padding_seconds: float = 3.0
    min_clip_seconds: float = 8.0
    max_clip_seconds: float = 35.0
    merge_gap_seconds: float = 6.0
    max_clips: int = 10
    export_reel: bool = True
    output_video_codec: str = "libx264"
    output_audio_codec: str = "aac"
    output_preset: str = "veryfast"
    output_crf: int = 23


SECTION_KEY_MAP: dict[str, dict[str, str]] = {
    "analysis": {
        "fps": "analysis_fps",
        "width": "analysis_width",
        "window_seconds": "analysis_window_seconds",
        "audio_sample_rate": "audio_sample_rate",
    },
    "scoring": {
        "audio_weight": "audio_weight",
        "motion_weight": "motion_weight",
        "score_threshold": "score_threshold",
        "detection_percentile": "detection_percentile",
    },
    "clips": {
        "padding_seconds": "clip_padding_seconds",
        "min_seconds": "min_clip_seconds",
        "max_seconds": "max_clip_seconds",
        "merge_gap_seconds": "merge_gap_seconds",
        "max_clips": "max_clips",
    },
    "export": {
        "make_reel": "export_reel",
        "video_codec": "output_video_codec",
        "audio_codec": "output_audio_codec",
        "preset": "output_preset",
        "crf": "output_crf",
    },
}


def _flatten_config(raw_data: dict[str, Any]) -> dict[str, Any]:
    flattened: dict[str, Any] = {}
    valid_keys = set(HighlightConfig.__dataclass_fields__)

    for key, value in raw_data.items():
        if key in SECTION_KEY_MAP and isinstance(value, dict):
            for nested_key, nested_value in value.items():
                target_key = SECTION_KEY_MAP[key].get(nested_key)
                if target_key:
                    flattened[target_key] = nested_value
        elif key in valid_keys:
            flattened[key] = value

    return flattened


def load_config(path: str | Path | None) -> HighlightConfig:
    if path is None:
        return HighlightConfig()

    config_path = Path(path)
    with config_path.open("rb") as handle:
        raw_data = tomllib.load(handle)

    flattened = _flatten_config(raw_data)
    return HighlightConfig(**flattened)
