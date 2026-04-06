from __future__ import annotations

import unittest

from gameplay_highlight_studio.segments import build_segments


class BuildSegmentsTests(unittest.TestCase):
    def test_merges_close_highlight_ranges(self) -> None:
        segments = build_segments(
            [0.1, 0.9, 0.95, 0.2, 0.88, 0.91, 0.1],
            window_seconds=2.0,
            duration=14.0,
            threshold=0.85,
            padding=1.0,
            min_clip=4.0,
            max_clip=20.0,
            merge_gap=3.0,
            max_clips=5,
        )

        self.assertEqual(len(segments), 1)
        self.assertAlmostEqual(segments[0].start, 1.0)
        self.assertAlmostEqual(segments[0].end, 13.0)

    def test_falls_back_to_strongest_peak_when_threshold_is_too_high(self) -> None:
        segments = build_segments(
            [0.1, 0.3, 0.4, 0.2],
            window_seconds=1.0,
            duration=4.0,
            threshold=0.8,
            padding=0.0,
            min_clip=3.0,
            max_clip=5.0,
            merge_gap=1.0,
            max_clips=5,
        )

        self.assertEqual(len(segments), 1)
        self.assertAlmostEqual(segments[0].peak_time, 2.5)
        self.assertGreaterEqual(segments[0].duration, 3.0)

    def test_trims_overly_long_segment_around_peak(self) -> None:
        segments = build_segments(
            [0.0, 0.9, 0.95, 0.92, 0.94, 0.91, 0.0],
            window_seconds=2.0,
            duration=14.0,
            threshold=0.85,
            padding=5.0,
            min_clip=4.0,
            max_clip=6.0,
            merge_gap=1.0,
            max_clips=5,
        )

        self.assertEqual(len(segments), 1)
        self.assertLessEqual(segments[0].duration, 6.0)
        self.assertLessEqual(segments[0].start, segments[0].peak_time)
        self.assertGreaterEqual(segments[0].end, segments[0].peak_time)


if __name__ == "__main__":
    unittest.main()
