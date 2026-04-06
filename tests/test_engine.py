from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from treasure_room.engine import generate_project


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=True, text=True, capture_output=True)


def probe_duration(path: Path) -> float:
    result = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(path),
        ]
    )
    payload = json.loads(result.stdout)
    return float(payload["format"]["duration"])


class TreasureRoomEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path(tempfile.mkdtemp(prefix="treasure_room_test_"))
        self.assets_dir = self.temp_dir / "assets"
        self.assets_dir.mkdir()

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_dir)

    def _create_video(self, name: str, color: str, duration: float) -> Path:
        path = self.assets_dir / name
        run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=240x426:d={duration}",
                "-pix_fmt",
                "yuv420p",
                str(path),
            ]
        )
        return path

    def _create_image(self, name: str, color: str) -> Path:
        path = self.assets_dir / name
        run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=240x426",
                "-frames:v",
                "1",
                str(path),
            ]
        )
        return path

    def _write_manifest(self, entries: list[dict[str, object]], name: str = "manifest.json") -> Path:
        manifest = self.temp_dir / name
        manifest.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
        return manifest

    def test_generate_both_outputs_and_render(self) -> None:
        morning = self._create_video("morning.mp4", "red", 4)
        ride = self._create_video("ride.mp4", "blue", 5)
        meal = self._create_image("meal.png", "yellow")
        sunset = self._create_video("sunset.mp4", "orange", 4)
        night = self._create_image("night.png", "purple")

        manifest = self._write_manifest(
            [
                {
                    "path": str(morning),
                    "captured_at": "2026-04-05T08:30:00+08:00",
                    "description": "出发前的街头和早餐",
                    "tags": ["morning", "出发", "daily"],
                },
                {
                    "path": str(ride),
                    "captured_at": "2026-04-05T10:00:00+08:00",
                    "description": "路上的移动镜头",
                    "tags": ["travel", "city", "action"],
                },
                {
                    "path": str(meal),
                    "captured_at": "2026-04-05T12:10:00+08:00",
                    "description": "午餐特写",
                    "tags": ["food", "特写"],
                },
                {
                    "path": str(sunset),
                    "captured_at": "2026-04-05T18:00:00+08:00",
                    "description": "海边日落高光",
                    "tags": ["sunset", "highlight", "hook"],
                },
                {
                    "path": str(night),
                    "captured_at": "2026-04-05T21:00:00+08:00",
                    "description": "夜景收尾镜头",
                    "tags": ["night", "ending"],
                },
            ]
        )

        output_dir = self.temp_dir / "output"
        result = generate_project(
            manifest_path=str(manifest),
            output_dir=str(output_dir),
            preferred_style="lofi",
            aspect="portrait",
            render=True,
        )

        self.assertEqual(result.analysis.decision, "both")
        self.assertIsNotNone(result.vlog)
        self.assertIsNotNone(result.short)
        self.assertEqual(result.vlog.selected_bgm_id, "lofi_day")
        self.assertTrue((output_dir / "analysis.json").exists())
        self.assertTrue((output_dir / "vlog.mp4").exists())
        self.assertTrue((output_dir / "short.mp4").exists())
        self.assertTrue((output_dir / "vlog.srt").exists())
        self.assertTrue((output_dir / "short_lofi_day.mp3").exists())

        short_duration = probe_duration(output_dir / "short.mp4")
        self.assertGreaterEqual(short_duration, 14.5)
        self.assertLessEqual(short_duration, 61.0)

    def test_short_only_when_materials_are_concentrated(self) -> None:
        clip1 = self._create_video("hook.mp4", "green", 3)
        clip2 = self._create_video("jump.mp4", "pink", 4)
        clip3 = self._create_video("closeup.mp4", "white", 4)

        manifest = self._write_manifest(
            [
                {
                    "path": str(clip1),
                    "captured_at": "2026-04-05T20:00:00+08:00",
                    "description": "第一眼就抓人的镜头",
                    "tags": ["hook", "action"],
                },
                {
                    "path": str(clip2),
                    "captured_at": "2026-04-05T20:05:00+08:00",
                    "description": "快速跳切动作",
                    "tags": ["speed", "action"],
                },
                {
                    "path": str(clip3),
                    "captured_at": "2026-04-05T20:07:00+08:00",
                    "description": "细节特写",
                    "tags": ["closeup", "特写"],
                },
            ],
            name="short_only_manifest.json",
        )

        output_dir = self.temp_dir / "short_only_output"
        result = generate_project(
            manifest_path=str(manifest),
            output_dir=str(output_dir),
            preferred_style="viral",
            render=False,
        )

        self.assertEqual(result.analysis.decision, "short")
        self.assertIsNone(result.vlog)
        self.assertIsNotNone(result.short)
        self.assertGreaterEqual(result.short.target_duration_seconds, 15.0)
        self.assertLessEqual(result.short.target_duration_seconds, 60.0)
        self.assertEqual(result.short.selected_bgm_id, "viral_electro")


if __name__ == "__main__":
    unittest.main()
