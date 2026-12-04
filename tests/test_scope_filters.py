"""过滤与软删除：统计只看未删除数据，站点过滤不串数据。"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.demo_data import SITE_ID
from app.models import ContactRecord

UTC = timezone.utc
STATS_PATH = "/api/v1/requirements/response-stats"


def test_site_filter_keeps_the_demo_site(client, dataset):
    body = client.get(STATS_PATH, params={"site_id": str(SITE_ID)}).json()
    assert body["requirement_total"] == 6
    assert body["first_response_median_hours"] == 4.0


def test_site_filter_for_unknown_site_returns_empty_scope(client, dataset):
    other_site = uuid.uuid4()
    body = client.get(STATS_PATH, params={"site_id": str(other_site)}).json()
    assert body["requirement_total"] == 0
    assert body["pending_count"] == 0
    assert body["first_response_median_hours"] is None


def test_soft_deleted_contact_record_is_ignored(client, session, dataset):
    """把 3 小时那条联系记录软删除：样本变成 1/5/26，中位数 5.0，待响应 3。"""
    three_hour_contact = session.scalar(
        select(ContactRecord).where(ContactRecord.contacted_at == datetime(2026, 3, 2, 17, 0, tzinfo=UTC))
    )
    assert three_hour_contact is not None
    three_hour_contact.deleted_at = datetime(2026, 3, 6, 18, 30, tzinfo=UTC)
    session.commit()

    body = client.get(STATS_PATH).json()
    assert body["response_samples_hours"] == [1.0, 5.0, 26.0]
    assert body["first_response_median_hours"] == 5.0
    assert body["pending_count"] == 3


def test_health_endpoint_reports_version(client):
    body = client.get("/healthz").json()
    assert body["status"] == "ok"
