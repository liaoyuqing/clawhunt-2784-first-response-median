"""可控时钟与业务无关的静态检查：统计只认注入时钟，不读系统时间。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.demo_data import ANALYSIS_TIME, WEEK_ANCHOR

UTC = timezone.utc
STATS_PATH = "/api/v1/requirements/response-stats"
DASHBOARD_PATH = "/api/v1/dashboard/metrics/requirement-response"


def test_clock_snapshot_before_later_contacts(client, clock, dataset):
    """拨回到 3 月 3 日 11:00：只有 1 小时和 3 小时两条已响应。"""
    clock.set(WEEK_ANCHOR + timedelta(hours=26))
    body = client.get(STATS_PATH).json()
    assert body["requirement_total"] == 3
    assert body["responded_count"] == 2
    assert body["first_response_median_hours"] == 2.0
    assert body["pending_count"] == 1


def test_clock_progression_walks_to_final_median(client, clock, dataset):
    clock.set(datetime(2026, 3, 3, 14, 30, tzinfo=UTC))
    middle = client.get(STATS_PATH).json()
    assert middle["first_response_median_hours"] == 3.0
    assert middle["pending_count"] == 0

    clock.set(ANALYSIS_TIME)
    final = client.get(DASHBOARD_PATH).json()
    assert final["first_response_median_hours"] == 4.0
    assert final["pending_count"] == 2


def test_application_code_never_reads_the_wall_clock_directly():
    """除 clock.py 外，业务代码不得出现裸调系统时间的写法。"""
    app_dir = Path(__file__).resolve().parents[1] / "app"
    offenders: list[str] = []
    for path in sorted(app_dir.rglob("*.py")):
        if path.name == "clock.py":
            continue
        text = path.read_text(encoding="utf-8")
        for needle in ("datetime.now(", "datetime.utcnow(", "time.time(", "date.today("):
            if needle in text:
                offenders.append(f"{path.name}: {needle}")
    assert offenders == []
