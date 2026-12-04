"""构造数据脚本的领域实现：6 条虚构需求 + 对应联系记录。

5 条已发布需求的首次有效联系分别在发布后 1/3/5/26 小时，第 5 条从未响应；
第 6 条为对照需求，只收到系统自动消息，用来验证它仍被判为未响应。
写入过程全部按可控时钟推进，时间字段一律取自时钟。
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.clock import Clock
from app.models import ContactChannel, ContactRecord, Requirement
from app.services.response_metrics import response_hours

UTC = timezone.utc

DEMO_NAMESPACE = uuid.UUID("6f1c5a4e-2b7d-5c8a-9e3f-0a1b2c3d4e5f")
ORG_ID = uuid.uuid5(DEMO_NAMESPACE, "org")
SITE_ID = uuid.uuid5(DEMO_NAMESPACE, "site")
OPERATOR_ID = uuid.uuid5(DEMO_NAMESPACE, "operator")
SYSTEM_ACTOR_ID = uuid.uuid5(DEMO_NAMESPACE, "system-actor")

WEEK_ANCHOR = datetime(2026, 3, 2, 9, 0, tzinfo=UTC)
ANALYSIS_TIME = datetime(2026, 3, 6, 18, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class DemoSegment:
    """一条构造需求的发布与联系计划。"""

    key: str
    title: str
    published_at: datetime
    contact_channel: str | None
    contact_delay_hours: float | None
    note: str

    @property
    def contact_at(self) -> datetime | None:
        if self.contact_channel is None or self.contact_delay_hours is None:
            return None
        return self.published_at + timedelta(hours=self.contact_delay_hours)

    @property
    def is_effective(self) -> bool:
        return self.contact_channel in {
            ContactChannel.PHONE.value,
            ContactChannel.WE_COM.value,
            ContactChannel.VISIT.value,
        }


DEMO_SEGMENTS: tuple[DemoSegment, ...] = (
    DemoSegment(
        key="req-1",
        title="企业会员空间年度续约咨询",
        published_at=WEEK_ANCHOR,
        contact_channel=ContactChannel.PHONE.value,
        contact_delay_hours=1.0,
        note="发布后 1 小时电话联系",
    ),
    DemoSegment(
        key="req-2",
        title="多站点会员权益同步咨询",
        published_at=WEEK_ANCHOR + timedelta(hours=5),
        contact_channel=ContactChannel.WE_COM.value,
        contact_delay_hours=3.0,
        note="发布后 3 小时企业微信沟通",
    ),
    DemoSegment(
        key="req-3",
        title="会员积分开放接口对接咨询",
        published_at=datetime(2026, 3, 3, 9, 30, tzinfo=UTC),
        contact_channel=ContactChannel.VISIT.value,
        contact_delay_hours=5.0,
        note="发布后 5 小时上门拜访",
    ),
    DemoSegment(
        key="req-4",
        title="会员数据看板定制询价",
        published_at=datetime(2026, 3, 3, 15, 0, tzinfo=UTC),
        contact_channel=ContactChannel.PHONE.value,
        contact_delay_hours=26.0,
        note="发布后 26 小时才电话联系",
    ),
    DemoSegment(
        key="req-5",
        title="小程序会员卡样式调整咨询",
        published_at=datetime(2026, 3, 4, 10, 0, tzinfo=UTC),
        contact_channel=None,
        contact_delay_hours=None,
        note="至今未响应",
    ),
    DemoSegment(
        key="req-6",
        title="会员等级规则配置咨询",
        published_at=datetime(2026, 3, 5, 11, 0, tzinfo=UTC),
        contact_channel=ContactChannel.SYSTEM_AUTO.value,
        contact_delay_hours=2.0,
        note="对照需求：只收到系统自动消息",
    ),
)


@dataclass(frozen=True, slots=True)
class DemoDataset:
    """构造结果，供脚本与测试引用。"""

    requirement_ids: dict[str, uuid.UUID]
    segments: tuple[DemoSegment, ...]
    analysis_time: datetime


def reset_demo_dataset(session: Session) -> None:
    """清空两张业务表，保证脚本与测试可重复执行。"""
    session.execute(delete(ContactRecord))
    session.execute(delete(Requirement))
    session.commit()


def build_demo_dataset(session: Session, clock: Clock) -> DemoDataset:
    """按计划拨动时钟写入 6 条需求与联系记录，最后把时钟停在分析时刻。"""
    requirement_ids: dict[str, uuid.UUID] = {}
    for segment in DEMO_SEGMENTS:
        clock.set(segment.published_at)
        published_moment = clock.now()
        requirement = Requirement(
            id=uuid.uuid5(DEMO_NAMESPACE, segment.key),
            org_id=ORG_ID,
            site_id=SITE_ID,
            title=segment.title,
            published_at=published_moment,
            status="published",
            created_at=published_moment,
            created_by=None,
            updated_at=published_moment,
            deleted_at=None,
        )
        session.add(requirement)
        session.flush()
        requirement_ids[segment.key] = requirement.id

        contact_at = segment.contact_at
        channel = segment.contact_channel
        if contact_at is None or channel is None:
            continue
        clock.set(contact_at)
        contact_moment = clock.now()
        actor = (
            SYSTEM_ACTOR_ID
            if channel == ContactChannel.SYSTEM_AUTO.value
            else OPERATOR_ID
        )
        session.add(
            ContactRecord(
                id=uuid.uuid5(DEMO_NAMESPACE, segment.key + "-contact"),
                org_id=ORG_ID,
                site_id=SITE_ID,
                requirement_id=requirement.id,
                channel=channel,
                contacted_at=contact_moment,
                contact_by=actor,
                summary=segment.note,
                created_at=contact_moment,
                created_by=actor,
                updated_at=contact_moment,
                deleted_at=None,
            )
        )
        session.flush()

    session.commit()
    clock.set(ANALYSIS_TIME)
    return DemoDataset(
        requirement_ids=requirement_ids,
        segments=DEMO_SEGMENTS,
        analysis_time=ANALYSIS_TIME,
    )


def describe_dataset(session: Session) -> list[dict[str, object]]:
    """把构造结果整理成可打印的表格行，用于运行报告取证。"""
    rows: list[dict[str, object]] = []
    for segment in DEMO_SEGMENTS:
        requirement_id = uuid.uuid5(DEMO_NAMESPACE, segment.key)
        record = session.get(Requirement, requirement_id)
        hours = None
        if record is not None and segment.contact_at is not None and segment.is_effective:
            hours = response_hours(record.published_at, segment.contact_at)
        rows.append(
            {
                "key": segment.key,
                "title": segment.title,
                "published_at": segment.published_at.isoformat(),
                "channel": segment.contact_channel or "none",
                "contacted_at": segment.contact_at.isoformat() if segment.contact_at else "none",
                "response_hours": hours,
                "effective": segment.is_effective,
                "note": segment.note,
            }
        )
    return rows
