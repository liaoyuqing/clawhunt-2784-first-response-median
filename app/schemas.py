"""响应模型：路由只做「领域结果 -> 响应体」的映射，两个接口共用本模块。"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.services.response_metrics import ResponseMetrics


class MetricsWindow(BaseModel):
    """统计窗口回显，便于调用方确认范围。"""

    org_id: uuid.UUID | None = None
    site_id: uuid.UUID | None = None
    published_from: datetime | None = None
    published_to: datetime | None = None


class PendingBreakdownOut(BaseModel):
    """待响应需求的构成。"""

    never_contacted: int = Field(description="从未收到任何联系的待响应需求数")
    system_auto_only: int = Field(description="仅收到系统自动消息的待响应需求数")


def _shared_payload(metrics: ResponseMetrics) -> dict[str, Any]:
    """两个接口共用的字段映射，口径完全一致。"""
    return {
        "as_of": metrics.as_of,
        "window": MetricsWindow(
            org_id=metrics.scope.org_id,
            site_id=metrics.scope.site_id,
            published_from=metrics.scope.published_from,
            published_to=metrics.scope.published_to,
        ),
        "requirement_total": metrics.requirement_total,
        "responded_count": metrics.responded_count,
        "pending_count": metrics.pending_count,
        "first_response_median_hours": metrics.first_response_median_hours,
        "over_24h_count": metrics.over_24h_count,
        "response_samples_hours": list(metrics.response_samples_hours),
        "pending_breakdown": PendingBreakdownOut(
            never_contacted=metrics.pending_breakdown.never_contacted,
            system_auto_only=metrics.pending_breakdown.system_auto_only,
        ),
    }


class RequirementResponseStats(BaseModel):
    """需求统计接口响应体。"""

    model_config = ConfigDict(extra="forbid")

    as_of: datetime
    window: MetricsWindow
    requirement_total: int
    responded_count: int
    pending_count: int
    first_response_median_hours: float | None
    over_24h_count: int
    response_samples_hours: list[float]
    pending_breakdown: PendingBreakdownOut

    @classmethod
    def from_metrics(cls, metrics: ResponseMetrics) -> "RequirementResponseStats":
        return cls(**_shared_payload(metrics))


class DashboardRequirementResponse(RequirementResponseStats):
    """驾驶舱指标接口响应体：在上面同一份指标之外，追加卡片元数据。"""

    generated_at: datetime
    metric_key: str = "requirement.first_response_median"
    card_title: str = "需求首次响应时长中位数（小时）"

    @classmethod
    def from_metrics(
        cls, metrics: ResponseMetrics, *, generated_at: datetime
    ) -> "DashboardRequirementResponse":
        payload = _shared_payload(metrics)
        payload["generated_at"] = generated_at
        return cls(**payload)
