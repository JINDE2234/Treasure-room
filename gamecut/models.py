from __future__ import annotations

from pydantic import BaseModel, Field


class TimeRange(BaseModel):
    """Half-open interval [start_sec, end_sec) in seconds."""

    start_sec: float = Field(ge=0)
    end_sec: float = Field(ge=0)

    def duration(self) -> float:
        return max(0.0, self.end_sec - self.start_sec)

    def overlaps(self, other: TimeRange) -> bool:
        return self.start_sec < other.end_sec and other.start_sec < self.end_sec


class EditPlan(BaseModel):
    """Segments of the source timeline to keep (after all detectors)."""

    source_path: str
    keep: list[TimeRange]
    duration_sec: float
