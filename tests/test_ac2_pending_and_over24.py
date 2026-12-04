"""AC2：待响应数为 2（含对照需求），超过 24 小时才响应数为 1。"""
from __future__ import annotations

from app.services.response_metrics import count_slower_than

STATS_PATH = "/api/v1/requirements/response-stats"


def test_pending_requirement_count_is_two(client, dataset):
    body = client.get(STATS_PATH).json()
    assert body["pending_count"] == 2
    assert body["requirement_total"] == 6
    assert body["responded_count"] == 4


def test_over_24h_count_is_one(client, dataset):
    body = client.get(STATS_PATH).json()
    assert body["over_24h_count"] == 1
    slow = [hours for hours in body["response_samples_hours"] if hours > 24]
    assert slow == [26.0]


def test_pending_breakdown_splits_the_two_pending_requirements(client, dataset):
    body = client.get(STATS_PATH).json()
    assert body["pending_breakdown"] == {"never_contacted": 1, "system_auto_only": 1}


def test_pending_requirements_are_not_part_of_median(client, dataset):
    """待响应需求既不记 0 也不记分析时刻差值，只单独计数。"""
    body = client.get(STATS_PATH).json()
    assert len(body["response_samples_hours"]) == body["responded_count"] == 4
    assert body["first_response_median_hours"] == 4.0


def test_over_threshold_boundary_is_strict():
    """恰好 24 小时不算「超过 24 小时」，26 小时才算。"""
    assert count_slower_than([24.0, 24.5, 1.0], 24.0) == 1
    assert count_slower_than([24.0, 23.9], 24.0) == 0
