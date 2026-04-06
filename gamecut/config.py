from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class GamecutSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GAMECUT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    silence_noise_db: float = Field(default=-35.0, description="silencedetect noise")
    silence_min_sec: float = Field(default=1.0, description="min silence length")
    silence_pad_before: float = Field(default=0.15)
    silence_pad_after: float = Field(default=0.15)
    intro_sec: float = Field(default=0.0)
    outro_sec: float = Field(default=0.0)
    video_codec: str = Field(default="libx264")
    audio_codec: str = Field(default="aac")
    x264_preset: str = Field(default="fast")
    crf: int = Field(default=20, ge=0, le=51)
