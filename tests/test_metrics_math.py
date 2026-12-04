"""口径函数单测：中位数、超阈值计数与跨时区小时差。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.services.response_metrics import count_slower_than, median_hours, response_hours


def test_median_of_even_sample_takes_mean_of_middle_two():
    assert median_hours([1.0, 3.0, 5.0, 26.0]) == 4.0


def test_median_of_odd_sample_takes_middle_one():
    assert median_hours([1.0, 3.0, 5.0]) == 3.0


def test_median_of_no_sample_is_none():
    assert median_hours([]) is None


def test_response_hours_normalizes_offset_aware_values():
    published = datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc)
    contacted = datetime(2026, 3, 2, 18, 0, tzinfo=timezone(timedelta(hours=8)))
    assert response_hours(published, contacted) == 1.0


def test_response_hours_treats_naive_values_as_utc():
    published = datetime(2026, 3, 2, 9, 0)
    contacted = datetime(2026, 3, 2, 12, 30)
    assert response_hours(published, contacted) == 3.5


def test_count_slower_than_is_strict_and_order_independent():
    assert count_slower_than([26.0, 1.0, 24.0], 24.0) == 1
    assert count_slower_than([], 24.0) == 0
