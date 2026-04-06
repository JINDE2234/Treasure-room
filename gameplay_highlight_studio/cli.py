from __future__ import annotations

from argparse import ArgumentParser, Namespace
from pathlib import Path

from gameplay_highlight_studio.config import HighlightConfig, load_config
from gameplay_highlight_studio.processing import (
    collect_video_files,
    summarize_processed_video,
    process_video,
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
        result = process_video(
            video_path,
            output_root=output_root,
            config=config,
            render_output=False,
            make_reel=False,
        )
        print()
        print("\n".join(summarize_processed_video(result)))

    return 0


def run_render(arguments: Namespace, config: HighlightConfig) -> int:
    videos = collect_video_files(arguments.inputs)
    if not videos:
        raise SystemExit("No videos found to render.")

    output_root = Path(arguments.output)
    for video_path in videos:
        result = process_video(
            video_path,
            output_root=output_root,
            config=config,
            render_output=True,
            make_reel=(config.export_reel and not arguments.no_reel),
        )
        print()
        print("\n".join(summarize_processed_video(result)))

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
