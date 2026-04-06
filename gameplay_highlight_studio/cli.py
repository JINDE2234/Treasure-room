from __future__ import annotations

from argparse import ArgumentParser, Namespace
from pathlib import Path
import json

from gameplay_highlight_studio.analysis import TimelineAnalysis, analyze_video
from gameplay_highlight_studio.config import HighlightConfig, load_config
from gameplay_highlight_studio.media import VideoInfo, build_highlight_reel, probe_video, render_clip
from gameplay_highlight_studio.segments import Segment, build_segments


VIDEO_EXTENSIONS = {".mp4", ".mkv", ".mov", ".webm", ".avi", ".m4v"}


def format_seconds(value: float) -> str:
    total_seconds = max(0, int(round(value)))
    minutes, seconds = divmod(total_seconds, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def collect_video_files(items: list[str]) -> list[Path]:
    discovered: list[Path] = []
    seen: set[Path] = set()

    for item in items:
        path = Path(item)
        if path.is_dir():
            matches = sorted(
                candidate
                for candidate in path.iterdir()
                if candidate.suffix.lower() in VIDEO_EXTENSIONS and candidate.is_file()
            )
        else:
            matches = [path]

        for candidate in matches:
            resolved = candidate.resolve()
            if resolved not in seen:
                discovered.append(candidate)
                seen.add(resolved)

    return discovered


def summarize_analysis(video: VideoInfo, timeline: TimelineAnalysis, segments: list[Segment]) -> None:
    print()
    print(f"[video] {video.path}")
    print(f"  duration: {format_seconds(video.duration)}")
    print(f"  threshold: {timeline.threshold:.2f}")
    print(f"  detected clips: {len(segments)}")
    for index, segment in enumerate(segments, start=1):
        print(
            "   "
            f"{index:02d}. {format_seconds(segment.start)} -> {format_seconds(segment.end)} "
            f"(score={segment.score:.2f})"
        )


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


def render_video(
    video: VideoInfo,
    segments: list[Segment],
    output_root: Path,
    config: HighlightConfig,
    make_reel: bool,
) -> None:
    video_output = output_root / video.path.stem
    video_output.mkdir(parents=True, exist_ok=True)

    clip_paths: list[Path] = []
    for index, segment in enumerate(segments, start=1):
        output_path = video_output / f"{index:02d}_{video.path.stem}_highlight.mp4"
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

    if make_reel and clip_paths:
        build_highlight_reel(
            clip_paths,
            video_output / "highlight_reel.mp4",
            has_audio=video.has_audio,
            video_codec=config.output_video_codec,
            audio_codec=config.output_audio_codec,
            preset=config.output_preset,
            crf=config.output_crf,
        )


def build_parser() -> ArgumentParser:
    parser = ArgumentParser(
        description="Automatically clip gameplay recordings into highlight segments.",
    )
    parser.add_argument(
        "--config",
        help="Path to a TOML config file. Defaults are used when omitted.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser("plan", help="Analyze videos and print highlight ranges.")
    plan_parser.add_argument("inputs", nargs="+", help="Video files or directories to analyze.")
    plan_parser.add_argument(
        "--output",
        default="output",
        help="Directory where analysis plans are written.",
    )

    render_parser = subparsers.add_parser("render", help="Analyze videos and export highlight clips.")
    render_parser.add_argument("inputs", nargs="+", help="Video files or directories to process.")
    render_parser.add_argument(
        "--output",
        default="output",
        help="Directory where clips are written.",
    )
    render_parser.add_argument(
        "--no-reel",
        action="store_true",
        help="Skip generating the stitched highlight reel.",
    )

    return parser


def run_plan(arguments: Namespace, config: HighlightConfig) -> int:
    videos = collect_video_files(arguments.inputs)
    if not videos:
        raise SystemExit("No videos found to analyze.")

    output_root = Path(arguments.output)
    for video_path in videos:
        video, timeline, segments = analyze_and_segment(video_path, config)
        summarize_analysis(video, timeline, segments)
        plan_path = write_plan_file(output_root / video.path.stem, video, timeline, segments)
        print(f"  saved plan: {plan_path}")

    return 0


def run_render(arguments: Namespace, config: HighlightConfig) -> int:
    videos = collect_video_files(arguments.inputs)
    if not videos:
        raise SystemExit("No videos found to render.")

    output_root = Path(arguments.output)
    for video_path in videos:
        video, timeline, segments = analyze_and_segment(video_path, config)
        summarize_analysis(video, timeline, segments)
        write_plan_file(output_root / video.path.stem, video, timeline, segments)
        render_video(
            video,
            segments,
            output_root,
            config,
            make_reel=(config.export_reel and not arguments.no_reel),
        )
        print(f"  rendered output: {output_root / video.path.stem}")

    return 0


def main() -> int:
    parser = build_parser()
    arguments = parser.parse_args()
    config = load_config(arguments.config)

    if arguments.command == "plan":
        return run_plan(arguments, config)
    if arguments.command == "render":
        return run_render(arguments, config)

    parser.error("Unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
