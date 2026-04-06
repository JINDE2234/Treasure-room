from __future__ import annotations

import json
from pathlib import Path

import click

from gamecut import __version__
from gamecut.config import GamecutSettings
from gamecut.detectors import FixedIntroOutroDetector, SilenceDetector
from gamecut.ffmpeg_util import (
    FFmpegError,
    build_trim_concat_filter,
    require_ffmpeg,
    run_ffmpeg_filter_complex,
)
from gamecut.planner import build_plan


@click.group()
@click.version_option(__version__, prog_name="gamecut")
def main() -> None:
    """自动剪辑游戏实况：基于 FFmpeg，可逐步加检测器。"""


@main.command("plan")
@click.argument("input_video", type=click.Path(exists=True, dir_okay=False))
@click.option("--json-out", "json_out", type=click.Path(), default=None)
def cmd_plan(input_video: str, json_out: str | None) -> None:
    """只生成剪辑计划（保留的时间段），不写输出视频。"""
    settings = GamecutSettings()
    detectors = _default_detectors(settings)
    try:
        require_ffmpeg()
        plan = build_plan(input_video, detectors)
    except FFmpegError as e:
        raise click.ClickException(str(e)) from e
    payload = {
        "source": plan.source_path,
        "duration_sec": plan.duration_sec,
        "keep": [
            {"start_sec": k.start_sec, "end_sec": k.end_sec, "duration_sec": k.duration()}
            for k in plan.keep
        ],
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if json_out:
        Path(json_out).write_text(text, encoding="utf-8")
        click.echo(f"已写入 {json_out}")
    else:
        click.echo(text)


@main.command("run")
@click.argument("input_video", type=click.Path(exists=True, dir_okay=False))
@click.argument("output_video", type=click.Path())
def cmd_run(input_video: str, output_video: str) -> None:
    """根据默认检测器剪辑并导出视频。"""
    settings = GamecutSettings()
    detectors = _default_detectors(settings)
    try:
        plan = build_plan(input_video, detectors)
        if not plan.keep:
            raise click.ClickException(
                "剪辑后没有可保留片段（可能全程被判定为静音或片头片尾占满）。"
                "请调低静音阈值或缩短片头/片尾。"
            )
        keep_tuples = [(k.start_sec, k.end_sec) for k in plan.keep]
        fc = build_trim_concat_filter(keep_tuples)
        run_ffmpeg_filter_complex(
            input_video,
            fc,
            output_video,
            video_codec=settings.video_codec,
            audio_codec=settings.audio_codec,
            preset=settings.x264_preset,
            crf=settings.crf,
        )
    except FFmpegError as e:
        raise click.ClickException(str(e)) from e
    click.echo(f"完成: {output_video}")


def _default_detectors(settings: GamecutSettings):
    return [
        FixedIntroOutroDetector(
            intro_sec=settings.intro_sec,
            outro_sec=settings.outro_sec,
        ),
        SilenceDetector(
            noise_db=settings.silence_noise_db,
            min_silence_sec=settings.silence_min_sec,
            pad_before_sec=settings.silence_pad_before,
            pad_after_sec=settings.silence_pad_after,
        ),
    ]


if __name__ == "__main__":
    main()
