"""需求首次响应时长的唯一计算入口。

口径（详见 METHODOLOGY.md）：
* 首次有效联系 = 电话 / 企业微信 / 拜访记录里最早的一条，系统自动消息不计；
* 中位数只在已响应需求上计算，待响应需求不进样本；
* 待响应需求单独计数，并区分「从未联系」与「仅有系统自动消息」；
* 超过阈值（默认 24 小时）才响应单独计数。
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.clock import as_utc
from app.config import DEFAULT_OVER_24_HOURS
from app.models import EFFECTIVE_CHANNELS, ContactChannel, ContactRecord, Requirement

SECONDS_PER_HOUR = 3600.0
HOURS_PRECISION = 4


@dataclass(frozen=True, slots=True)
class MetricsScope:
    """统计窗口：组织、站点与发布时间范围。"""

    org_id: uuid.UUID | None = None
    site_id: uuid.UUID | None = None
    published_from: datetime | None = None
    published_to: datetime | None = None


@dataclass(frozen=True, slots=True)
class PendingBreakdown:
    """待响应需求的构成：从未联系、仅有系统自动消息。"""

    never_contacted: int = 0
    system_auto_only: int = 0


@dataclass(frozen=True, slots=True)
class ResponseMetrics:
    """一次统计的完整结果，两个接口共用同一份数据。"""

    as_of: datetime
    scope: MetricsScope
    requirement_total: int
    responded_count: int
    pending_count: int
    first_response_median_hours: float | None
    over_24h_count: int
    response_samples_hours: tuple[float, ...] = field(default_factory=tuple)
    pending_breakdown: PendingBreakdown = field(default_factory=PendingBreakdown)


def response_hours(published_at: datetime, first_contacted_at: datetime) -> float:
    """两个时间点之间的小时数，统一按 UTC 归一后计算。"""
    delta = as_utc(first_contacted_at) - as_utc(published_at)
    return round(delta.total_seconds() / SECONDS_PER_HOUR, HOURS_PRECISION)


def median_hours(samples: Sequence[float]) -> float | None:
    """中位数；样本量为偶数时取中间两个的均值，无样本时返回 None。"""
    if not samples:
        return None
    ordered = sorted(samples)
    size = len(ordered)
    middle = size // 2
    if size % 2 == 1:
        return round(ordered[middle], HOURS_PRECISION)
    return round((ordered[middle - 1] + ordered[middle]) / 2.0, HOURS_PRECISION)


def count_slower_than(samples: Sequence[float], threshold_hours: float) -> int:
    """严格大于阈值的样本数；恰好等于阈值不算「超过」。"""
    return sum(1 for value in samples if value > threshold_hours)


def _first_contacted_subquery(as_of: datetime):
    return (
        select(
            ContactRecord.requirement_id.label("requirement_id"),
            func.min(ContactRecord.contacted_at).label("first_contacted_at"),
        )
        .where(
            ContactRecord.deleted_at.is_(None),
            ContactRecord.channel.in_(EFFECTIVE_CHANNELS),
            ContactRecord.contacted_at <= as_of,
        )
        .group_by(ContactRecord.requirement_id)
        .subquery("first_effective_contact")
    )


def compute_response_metrics(
    session: Session,
    *,
    as_of: datetime,
    org_id: uuid.UUID | None = None,
    site_id: uuid.UUID | None = None,
    published_from: datetime | None = None,
    published_to: datetime | None = None,
    over24_threshold_hours: float = DEFAULT_OVER_24_HOURS,
) -> ResponseMetrics:
    """按口径算出一次完整的响应时长统计。"""
    moment = as_utc(as_of)
    first_contact = _first_contacted_subquery(moment)
    statement = (
        select(
            Requirement.id,
            Requirement.published_at,
            first_contact.c.first_contacted_at,
        )
        .outerjoin(first_contact, first_contact.c.requirement_id == Requirement.id)
        .where(
            Requirement.deleted_at.is_(None),
            Requirement.published_at <= moment,
        )
        .order_by(Requirement.published_at, Requirement.id)
    )
    if org_id is not None:
        statement = statement.where(Requirement.org_id == org_id)
    if site_id is not None:
        statement = statement.where(Requirement.site_id == site_id)
    if published_from is not None:
        statement = statement.where(Requirement.published_at >= as_utc(published_from))
    if published_to is not None:
        statement = statement.where(Requirement.published_at <= as_utc(published_to))

    rows = session.execute(statement).all()

    samples: list[float] = []
    pending_ids: list[uuid.UUID] = []
    for row in rows:
        published_at = row[1]
        first_contacted_at = row[2]
        if first_contacted_at is None:
            pending_ids.append(row[0])
            continue
        samples.append(response_hours(published_at, first_contacted_at))

    automatic_only = _count_system_auto_only(session, pending_ids, moment)
    pending_breakdown = PendingBreakdown(
        never_contacted=len(pending_ids) - automatic_only,
        system_auto_only=automatic_only,
    )

    return ResponseMetrics(
        as_of=moment,
        scope=MetricsScope(
            org_id=org_id,
            site_id=site_id,
            published_from=as_utc(published_from) if published_from else None,
            published_to=as_utc(published_to) if published_to else None,
        ),
        requirement_total=len(rows),
        responded_count=len(samples),
        pending_count=len(pending_ids),
        first_response_median_hours=median_hours(samples),
        over_24h_count=count_slower_than(samples, over24_threshold_hours),
        response_samples_hours=tuple(samples),
        pending_breakdown=pending_breakdown,
    )


def _count_system_auto_only(
    session: Session,
    pending_ids: Sequence[uuid.UUID],
    as_of: datetime,
) -> int:
    """待响应需求里，只收到过系统自动消息的条数。"""
    if not pending_ids:
        return 0
    statement = (
        select(ContactRecord.requirement_id)
        .where(
            ContactRecord.requirement_id.in_(list(pending_ids)),
            ContactRecord.channel == ContactChannel.SYSTEM_AUTO.value,
            ContactRecord.deleted_at.is_(None),
            ContactRecord.contacted_at <= as_of,
        )
        .distinct()
    )
    return len(set(session.scalars(statement).all()))
