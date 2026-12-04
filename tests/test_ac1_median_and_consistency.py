"""AC1：首次响应时长中位数为 4.0 小时，两个接口返回一致。"""
from __future__ import annotations

import statistics
from datetime import datetime

STATS_PATH = "/api/v1/requirements/response-stats"
DASHBOARD_PATH = "/api/v1/dashboard/metrics/requirement-response"

SHARED_KEYS = (
    "as_of",
    "window",
    "requirement_total",
    "responded_count",
    "pending_count",
    "first_response_median_hours",
    "over_24h_count",
    "response_samples_hours",
    "pending_breakdown",
)


def test_first_response_median_is_four_hours(client, dataset):
    body = client.get(STATS_PATH).json()
    assert body["first_response_median_hours"] == 4.0
    assert body["response_samples_hours"] == [1.0, 3.0, 5.0, 26.0]


def test_median_matches_reference_calculation(client, dataset):
    """与 statistics.median 对拍，排除手写分支误差。"""
    samples = client.get(STATS_PATH).json()["response_samples_hours"]
    expected = statistics.median(samples)
    assert expected == 4.0
    assert client.get(STATS_PATH).json()["first_response_median_hours"] == expected


def test_two_endpoints_report_identical_metrics(client, dataset):
    stats = client.get(STATS_PATH).json()
    dashboard = client.get(DASHBOARD_PATH).json()
    for key in SHARED_KEYS:
        assert key in dashboard, key
        assert stats[key] == dashboard[key], key
    assert dashboard["first_response_median_hours"] == 4.0
    assert dashboard["pending_count"] == 2


def test_dashboard_adds_card_metadata_without_changing_metrics(client, dataset):
    stats = client.get(STATS_PATH).json()
    dashboard = client.get(DASHBOARD_PATH).json()
    assert dashboard["metric_key"] == "requirement.first_response_median"
    assert dashboard["card_title"]
    generated_at = datetime.fromisoformat(dashboard["generated_at"].replace("Z", "+00:00"))
    assert generated_at == datetime.fromisoformat(stats["as_of"].replace("Z", "+00:00"))


def test_stats_endpoint_returns_two_decimal_free_float(client, dataset):
    """中位数是浮点数 4.0，不是字符串，也不带多余精度。"""
    value = client.get(STATS_PATH).json()["first_response_median_hours"]
    assert isinstance(value, float)
    assert round(value, 6) == 4.0
