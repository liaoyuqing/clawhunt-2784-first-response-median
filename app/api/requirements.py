"""需求统计接口。"""
from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Query

from app.deps import ClockDep, SessionDep, SettingsDep
from app.schemas import RequirementResponseStats
from app.services.response_metrics import compute_response_metrics

router = APIRouter(prefix="/api/v1/requirements", tags=["requirements"])


@router.get(
    "/response-stats",
    response_model=RequirementResponseStats,
    summary="需求首次响应时长统计",
)
def read_response_stats(
    session: SessionDep,
    clock: ClockDep,
    settings: SettingsDep,
    org_id: uuid.UUID | None = Query(default=None, description="按组织过滤"),
    site_id: uuid.UUID | None = Query(default=None, description="按站点过滤"),
    published_from: datetime | None = Query(default=None, description="发布时间下界"),
    published_to: datetime | None = Query(default=None, description="发布时间上界"),
) -> RequirementResponseStats:
    """返回响应时长中位数、待响应数、超阈值响应数，口径见 METHODOLOGY.md。"""
    metrics = compute_response_metrics(
        session,
        as_of=clock.now(),
        org_id=org_id,
        site_id=site_id,
        published_from=published_from,
        published_to=published_to,
        over24_threshold_hours=settings.over24_threshold_hours,
    )
    return RequirementResponseStats.from_metrics(metrics)
