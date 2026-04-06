from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable
import json

from gameplay_highlight_studio.analysis import TimelineAnalysis, analyze_video
from gameplay_highlight_studio.config import HighlightConfig
from gameplay_highlight_studio.media import VideoInfo, build_highlight_reel, probe_video, render_clip
from gameplay_highlight_studio.segments import Segment, build_segments


VIDEO_EXTENSIONS = {".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v"}

LogCallback = Callable[[str], None]


@dataclass(slots=True)
class ProcessedVideo:
    video: VideoInfo
    timeline: TimelineAnalysis
    segments: list[Segment]
    output_directory: Path
    plan_path: Path
    clip_paths: list[Path]
    reel_path: Path | None


def format_seconds(value: float) -> str:
    total_seconds = max(0, int(round(value)))
    minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def collect_video_files(items: list[str | Path]) -> list[Path]:
    discovered: list[Path] = []
    seen: set[Path] = set()

    for item in items:
        path = Path(item).expanduser()
        if path.is_dir():
            matches = sorted(
                candidate
                for candidate in path.rglob("*")
                if candidate.is_file() and candidate.suffix.lower() in VIDEO_EXTENSIONS
            )
        else:
            matches = [path]

        for candidate in matches:
            resolved = candidate.resolve()
            if resolved not in seen:
                discovered.append(candidate)
                seen.add(resolved)

    return discovered


def write_plan_file(
    output_directory: Path,
    video: VideoInfo,
    timeline: TimelineAnalysis,
    segments: list[Segment],
) -> Path:
    output_directory.mkdir(parents=True, exist_ok=True)
    plan_path = output_directory / "segments.json"
    payload = {
        "video": str(video.path),
        "duration_seconds": video.duration,
        "threshold": timeline.threshold,
        "segments": [
            {
                "index": index,
                "start_seconds": segment.start,
                "end_seconds": segment.end,
                "duration_seconds": segment.duration,
                "peak_time_seconds": segment.peak_time,
                "score": segment.score,
            }
            for index, segment in enumerate(segments, start=1)
        ],
    }
    plan_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return plan_path


def analyze_and_segment(video_path: Path, config: HighlightConfig) -> tuple[VideoInfo, TimelineAnalysis, list[Segment]]:
    video = probe_video(video_path)
    timeline = analyze_video(video, config)
    segments = build_segments(
        timeline.combined_scores,
        window_seconds=timeline.window_seconds,
        duration=timeline.duration,
        threshold=timeline.threshold,
        padding=config.clip_padding_seconds,
        min_clip=config.min_clip_seconds,
        max_clip=config.max_clip_seconds,
        merge_gap=config.merge_gap_seconds,
        max_clips=config.max_clips,
    )
    return video, timeline, segments


def summarize_processed_video(result: ProcessedVideo) -> list[str]:
    lines = [
        f"[video] {result.video.path}",
        f"  duration: {format_seconds(result.video.duration)}",
        f"  threshold: {result.timeline.threshold:.2f}",
        f"  detected clips: {len(result.segments)}",
    ]
    for index, segment in enumerate(result.segments, start=1):
        lines.append(
            "   "
            f"{index:02d}. {format_seconds(segment.start)} -> {format_seconds(segment.end)} "
            f"(score={segment.score:.2f})"
        )

    lines.append(f"  saved plan: {result.plan_path}")
    if result.clip_paths:
        lines.append(f"  rendered output: {result.output_directory}")
    if result.reel_path is not None:
        lines.append(f"  stitched reel: {result.reel_path}")
    return lines


def format_result_summary(result: ProcessedVideo) -> str:
    return "\n".join(summarize_processed_video(result))


def _emit(logger: LogCallback | None, message: str) -> None:
    if logger is not None:
        logger(message)


def render_video(
    video: VideoInfo,
    segments: list[Segment],
    output_root: Path,
    config: HighlightConfig,
    make_reel: bool,
    *,
    logger: LogCallback | None = None,
) -> tuple[list[Path], Path | None]:
    video_output = output_root / video.path.stem
    video_output.mkdir(parents=True, exist_ok=True)

    clip_paths: list[Path] = []
    for index, segment in enumerate(segments, start=1):
        output_path = video_output / f"{index:02d}_{video.path.stem}_highlight.mp4"
        _emit(
            logger,
            "  "
            f"rendering clip {index}/{len(segments)}: "
            f"{format_seconds(segment.start)} -> {format_seconds(segment.end)}",
        )
        render_clip(
            video.path,
            output_path,
            start_seconds=segment.start,
            end_seconds=segment.end,
            has_audio=video.has_audio,
            video_codec=config.output_video_codec,
            audio_codec=config.output_audio_codec,
            preset=config.output_preset,
            crf=config.output_crf,
        )
        clip_paths.append(output_path)

    reel_path: Path | None = None
    if make_reel and clip_paths:
        reel_path = video_output / "highlight_reel.mp4"
        _emit(logger, "  stitching highlight reel")
        build_highlight_reel(
            clip_paths,
            reel_path,
            has_audio=video.has_audio,
            video_codec=config.output_video_codec,
            audio_codec=config.output_audio_codec,
            preset=config.output_preset,
            crf=config.output_crf,
        )

    return clip_paths, reel_path


def process_video(
    video_path: Path,
    *,
    output_root: Path,
    config: HighlightConfig,
    render_output: bool,
    make_reel: bool,
    logger: LogCallback | None = None,
) -> ProcessedVideo:
    _emit(logger, "")
    _emit(logger, f"[video] {video_path}")
    video, timeline, segments = analyze_and_segment(video_path, config)

    _emit(logger, f"  duration: {format_seconds(video.duration)}")
    _emit(logger, f"  threshold: {timeline.threshold:.2f}")
    _emit(logger, f"  detected clips: {len(segments)}")
    for index, segment in enumerate(segments, start=1):
        _emit(
            logger,
            "   "
            f"{index:02d}. {format_seconds(segment.start)} -> {format_seconds(segment.end)} "
            f"(score={segment.score:.2f})",
        )

    output_directory = output_root / video.path.stem
    plan_path = write_plan_file(output_directory, video, timeline, segments)
    _emit(logger, f"  saved plan: {plan_path}")

    clip_paths: list[Path] = []
    reel_path: Path | None = None
    if render_output:
        clip_paths, reel_path = render_video(
            video,
            segments,
            output_root,
            config,
            make_reel=make_reel,
            logger=logger,
        )
        _emit(logger, f"  rendered output: {output_directory}")

    return ProcessedVideo(
        video=video,
        timeline=timeline,
        segments=segments,
        output_directory=output_directory,
        plan_path=plan_path,
        clip_paths=clip_paths,
        reel_path=reel_path,
    )


def process_inputs(
    items: list[str | Path],
    *,
    output_root: Path,
    config: HighlightConfig,
    render_output: bool,
    make_reel: bool,
    logger: LogCallback | None = None,
) -> list[ProcessedVideo]:
    videos = collect_video_files(items)
    if not videos:
        action = "render" if render_output else "analyze"
        raise ValueError(f"No videos found to {action}.")

    results: list[ProcessedVideo] = []
    for index, video_path in enumerate(videos, start=1):
        _emit(logger, f"==> Processing {index}/{len(videos)}: {video_path.name}")
        result = process_video(
            video_path,
            output_root=output_root,
            config=config,
            render_output=render_output,
            make_reel=make_reel,
            logger=logger,
        )
        results.append(result)

    return results
