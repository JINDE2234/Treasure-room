from gamecut.planner import invert_remove_to_keep
from gamecut.models import TimeRange


def test_invert_simple_gap():
    keep = invert_remove_to_keep(10.0, [TimeRange(start_sec=2.0, end_sec=4.0)])
    assert len(keep) == 2
    assert keep[0].start_sec == 0.0 and keep[0].end_sec == 2.0
    assert keep[1].start_sec == 4.0 and keep[1].end_sec == 10.0


def test_invert_merge_overlap():
    keep = invert_remove_to_keep(
        10.0,
        [
            TimeRange(start_sec=1.0, end_sec=3.0),
            TimeRange(start_sec=2.5, end_sec=5.0),
        ],
    )
    assert len(keep) == 2
    assert keep[0].end_sec == 1.0
    assert keep[1].start_sec == 5.0
