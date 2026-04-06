from __future__ import annotations

from gamecut.detectors.base import CutDetector
from gamecut.models import TimeRange


class FixedIntroOutroDetector(CutDetector):
    """Remove fixed-length intro/outro from start and end."""

    name = "intro_outro"

    def __init__(self, intro_sec: float = 0.0, outro_sec: float = 0.0) -> None:
        self.intro_sec = intro_sec
        self.outro_sec = outro_sec

    def detect_remove(self, source_path: str, duration_sec: float) -> list[TimeRange]:
        out: list[TimeRange] = []
        if self.intro_sec > 0 and duration_sec > 0:
            out.append(
                TimeRange(
                    start_sec=0.0,
                    end_sec=min(self.intro_sec, duration_sec),
                )
            )
        if self.outro_sec > 0 and duration_sec > self.outro_sec:
            out.append(
                TimeRange(
                    start_sec=max(0.0, duration_sec - self.outro_sec),
                    end_sec=duration_sec,
                )
            )
        return out
