"""业务表模型：统一包含 id(UUID)、org_id、site_id 与审计、软删除字段。"""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class ContactChannel(str, Enum):
    """联系记录渠道。前三种属于「有效联系」，系统自动消息不算响应。"""

    PHONE = "phone"
    WE_COM = "wecom"
    VISIT = "visit"
    SYSTEM_AUTO = "system_auto"


EFFECTIVE_CHANNELS: tuple[str, ...] = (
    ContactChannel.PHONE.value,
    ContactChannel.WE_COM.value,
    ContactChannel.VISIT.value,
)


class AuditMixin:
    """工单统一技术约定里的审计与软删除字段。"""

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Requirement(AuditMixin, Base):
    """会员发布的需求单。published_at 是响应时长计算的起点。"""

    __tablename__ = "requirements"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="published")

    __table_args__ = (
        Index("ix_requirements_org_published", "org_id", "published_at"),
        Index("ix_requirements_site_published", "site_id", "published_at"),
    )


class ContactRecord(AuditMixin, Base):
    """员工与需求方的联系记录，含系统自动消息（channel=system_auto）。"""

    __tablename__ = "contact_records"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    requirement_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("requirements.id"), nullable=False
    )
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    contacted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    contact_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    summary: Mapped[str | None] = mapped_column(String(200), nullable=True)

    __table_args__ = (
        Index("ix_contact_records_requirement_at", "requirement_id", "contacted_at"),
    )
