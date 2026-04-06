from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal


MediaType = Literal["video", "image", "audio", "unknown"]
OutputType = Literal["vlog", "short"]


@dataclass(slots=True)
class MediaAsset:
    path: Path
    media_type: MediaType
    duration: float
    width: int = 0
    height: int = 0
    has_audio: bool = False
    creation_ts: float = 0.0

    @property
    def is_visual(self) -> bool:
        return self.media_type in {"video", "image"}


@dataclass(slots=True)
class Segment:
    source: Path
    start: float
    duration: float
    caption: str
    media_type: MediaType


@dataclass(slots=True)
class BuildDecision:
    can_make_vlog: bool
    can_make_short: bool
    reasons: list[str] = field(default_factory=list)


@dataclass(slots=True)
class VideoPlan:
    output_type: OutputType
    total_duration: float
    segments: list[Segment]
    resolution: tuple[int, int]
    subtitle_path: Path | None = None

