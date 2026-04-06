from __future__ import annotations

import argparse
import sys
from pathlib import Path

from treasure_room.engine import EngineError, generate_project, result_to_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="treasure-room",
        description="Automatically decide whether a material set fits vlog, short, or both and render rough cuts.",
    )
    parser.add_argument("--input-dir", help="Directory that contains media assets.")
    parser.add_argument("--manifest", help="JSON manifest describing media assets.")
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory where analysis, plans, subtitles, BGM previews, and videos will be written.",
    )
    parser.add_argument(
        "--format",
        dest="requested_format",
        choices=["auto", "vlog", "short", "both"],
        default="auto",
        help="Requested output format. auto keeps the engine decision.",
    )
    parser.add_argument(
        "--music-style",
        help="Preferred BGM style, such as lofi, cinematic, travel, or viral.",
    )
    parser.add_argument(
        "--aspect",
        choices=["portrait", "landscape"],
        default="portrait",
        help="Output aspect ratio.",
    )
    parser.add_argument(
        "--skip-render",
        action="store_true",
        help="Only generate analysis and editing plans without rendering videos or BGM previews.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.input_dir and not args.manifest:
        parser.error("either --input-dir or --manifest is required")

    output_dir = Path(args.output_dir).resolve()
    try:
        result = generate_project(
            input_dir=args.input_dir,
            manifest_path=args.manifest,
            output_dir=str(output_dir),
            requested_format=args.requested_format,
            preferred_style=args.music_style,
            aspect=args.aspect,
            render=not args.skip_render,
        )
    except EngineError as exc:
        print(f"[treasure-room] {exc}", file=sys.stderr)
        return 2

    print(result_to_json(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
