from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


def run(cmd: list[str]) -> None:
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{completed.stderr}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate synthetic media for autovlog e2e tests.")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    out = Path(args.output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    # 4 videos, different styles and durations.
    for idx, color in enumerate(["red", "blue", "green", "purple"], start=1):
        run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=1280x720:d=18",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=18",
                "-vf",
                f"drawtext=text='clip{idx}':x=(w-text_w)/2:y=(h-text_h)/2:fontsize=72:fontcolor=white",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                str(out / f"clip_{idx:02d}.mp4"),
            ]
        )

    # 2 images
    for idx, color in enumerate(["orange", "yellow"], start=1):
        run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=1920x1080:d=1",
                "-vf",
                f"drawtext=text='image{idx}':x=(w-text_w)/2:y=(h-text_h)/2:fontsize=86:fontcolor=black",
                "-frames:v",
                "1",
                str(out / f"image_{idx:02d}.jpg"),
            ]
        )

    # Optional bgm candidate.
    run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=523.25:duration=90",
            "-c:a",
            "aac",
            str(out / "bgm_demo.m4a"),
        ]
    )
    print(f"Demo assets generated in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
