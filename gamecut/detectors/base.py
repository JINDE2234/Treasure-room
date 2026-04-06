from __future__ import annotations

from abc import ABC, abstractmethod

from gamecut.models import TimeRange


class CutDetector(ABC):
    """Produces timeline ranges to *remove* (inverse of keep)."""

    name: str

    @abstractmethod
    def detect_remove(self, source_path: str, duration_sec: float) -> list[TimeRange]:
        pass
