from __future__ import annotations

from gamecut.detectors.base import CutDetector
from gamecut.ffmpeg_util import detect_silence_intervals
from gamecut.models import TimeRange


class SilenceDetector(CutDetector):
    name = "silence"

    def __init__(
        self,
        noise_db: float = -35.0,
        min_silence_sec: float = 1.0,
        pad_before_sec: float = 0.15,
        pad_after_sec: float = 0.15,
    ) -> None:
        self.noise_db = noise_db
        self.min_silence_sec = min_silence_sec
        self.pad_before_sec = pad_before_sec
        self.pad_after_sec = pad_after_sec

    def detect_remove(self, source_path: str, duration_sec: float) -> list[TimeRange]:
        raw = detect_silence_intervals(
            source_path,
            noise_db=self.noise_db,
            min_duration=self.min_silence_sec,
        )
        out: list[TimeRange] = []
        for start, end in raw:
            s = max(0.0, start - self.pad_before_sec)
            e = min(duration_sec, end + self.pad_after_sec)
            if e > s:
                out.append(TimeRange(start_sec=s, end_sec=e))
        return out
