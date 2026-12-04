"""管理驾驶舱指标接口。"""
from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Query

from app.deps import ClockDep, SessionDep, SettingsDep
from app.schemas import DashboardRequirementResponse
from app.services.response_metrics import compute_response_metrics

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get(
    "/metrics/requirement-response",
    response_model=DashboardRequirementResponse,
    summary="驾驶舱：需求首次响应时长卡片",
)
def read_requirement_response_card(
    session: SessionDep,
    clock: ClockDep,
    settings: SettingsDep,
    org_id: uuid.UUID | None = Query(default=None, description="按组织过滤"),
    site_id: uuid.UUID | None = Query(default=None, description="按站点过滤"),
    published_from: datetime | None = Query(default=None, description="发布时间下界"),
    published_to: datetime | None = Query(default=None, description="发布时间上界"),
) -> DashboardRequirementResponse:
    """与需求统计接口共用同一个 service 函数，保证两个接口返回值一致。"""
    moment = clock.now()
    metrics = compute_response_metrics(
        session,
        as_of=moment,
        org_id=org_id,
        site_id=site_id,
        published_from=published_from,
        published_to=published_to,
        over24_threshold_hours=settings.over24_threshold_hours,
    )
    return DashboardRequirementResponse.from_metrics(metrics, generated_at=moment)
