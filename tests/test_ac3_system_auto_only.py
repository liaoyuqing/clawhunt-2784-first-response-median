"""AC3：只有系统自动消息的对照需求仍判为未响应。"""
from __future__ import annotations

from sqlalchemy import func, select

from app.demo_data import SYSTEM_ACTOR_ID
from app.models import ContactChannel, ContactRecord

STATS_PATH = "/api/v1/requirements/response-stats"
CONTROL_KEY = "req-6"


def test_system_auto_record_is_persisted(session, dataset):
    total = session.scalar(
        select(func.count())
        .select_from(ContactRecord)
        .where(ContactRecord.channel == ContactChannel.SYSTEM_AUTO.value)
    )
    assert total == 1


def test_control_requirement_has_only_the_system_auto_record(session, dataset):
    control_id = dataset.requirement_ids[CONTROL_KEY]
    records = session.scalars(
        select(ContactRecord).where(ContactRecord.requirement_id == control_id)
    ).all()
    assert [record.channel for record in records] == [ContactChannel.SYSTEM_AUTO.value]
    assert records[0].contact_by == SYSTEM_ACTOR_ID


def test_control_requirement_is_pending_not_responded(client, dataset):
    body = client.get(STATS_PATH).json()
    assert body["pending_count"] == 2
    assert body["pending_breakdown"]["system_auto_only"] == 1
    # 若把系统自动消息当响应，样本里会多出 2.0 小时并把中位数拉低到 3.0
    assert 2.0 not in body["response_samples_hours"]
    assert body["responded_count"] == 4
    assert body["first_response_median_hours"] == 4.0
