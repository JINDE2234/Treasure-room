from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from gameplay_highlight_studio.processing import collect_video_files


class CollectVideoFilesTests(unittest.TestCase):
    def test_collects_files_from_directory_and_deduplicates(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            first = root / "clip1.mp4"
            second = root / "clip2.mkv"
            ignored = root / "notes.txt"

            first.write_bytes(b"")
            second.write_bytes(b"")
            ignored.write_text("ignore", encoding="utf-8")

            collected = collect_video_files([str(root), str(first)])

            self.assertEqual(collected, [first, second])


if __name__ == "__main__":
    unittest.main()
