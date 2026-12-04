"""初始 schema：requirements 与 contact_records。

Revision ID: 0001_initial
Revises:
Create Date: 2026-03-01 09:00:00 UTC
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "requirements",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_requirements"),
    )
    op.create_index(
        "ix_requirements_org_published", "requirements", ["org_id", "published_at"]
    )
    op.create_index(
        "ix_requirements_site_published", "requirements", ["site_id", "published_at"]
    )

    op.create_table(
        "contact_records",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("org_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("site_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("requirement_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("contacted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("contact_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("summary", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["requirement_id"], ["requirements.id"], name="fk_contact_records_requirement"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_contact_records"),
    )
    op.create_index(
        "ix_contact_records_requirement_at",
        "contact_records",
        ["requirement_id", "contacted_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_contact_records_requirement_at", table_name="contact_records")
    op.drop_table("contact_records")
    op.drop_index("ix_requirements_site_published", table_name="requirements")
    op.drop_index("ix_requirements_org_published", table_name="requirements")
    op.drop_table("requirements")
