"""运行配置：全部来自环境变量，代码与仓库中不留连接串、口令与密钥。

DATABASE_URL 必须显式给出且指向 PostgreSQL 16：缺变量或非 PostgreSQL 连接串直接报错，
不提供 SQLite 回落路径（订单统一技术约定）。
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

DEFAULT_OVER_24_HOURS = 24.0
POSTGRES_PREFIXES = ("postgresql://", "postgresql+psycopg://", "postgresql+psycopg2://")


class DatabaseUrlError(RuntimeError):
    """连接串缺失或不是 PostgreSQL 时抛出，绝不做静默回落。"""


def require_postgres_url(raw: str | None, source: str) -> str:
    """校验连接串：为空或不是 PostgreSQL 一律报错。"""
    url = (raw or "").strip()
    if not url:
        raise DatabaseUrlError(
            f"{source} 未设置：需要 PostgreSQL 16 连接串（形如 postgresql+psycopg://用户:口令@主机/库名）"
        )
    if not url.startswith(POSTGRES_PREFIXES):
        scheme = url.split(":", 1)[0]
        raise DatabaseUrlError(f"{source} 必须是 PostgreSQL 连接串，实际 scheme 为 {scheme!r}；不回落 SQLite")
    return url


@dataclass(frozen=True, slots=True)
class Settings:
    """应用配置快照。数字阈值可用环境变量覆盖，不做代码内魔法数。"""

    database_url: str
    over24_threshold_hours: float = DEFAULT_OVER_24_HOURS
    auto_create_schema: bool = False

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        source = os.environ if env is None else env
        raw_threshold = source.get("FIRST_RESPONSE_OVER24_HOURS", "").strip()
        threshold = float(raw_threshold) if raw_threshold else DEFAULT_OVER_24_HOURS
        flag = source.get("AUTO_CREATE_SCHEMA", "").strip().lower()
        url = require_postgres_url(source.get("DATABASE_URL"), "环境变量 DATABASE_URL")
        return cls(
            database_url=url,
            over24_threshold_hours=threshold,
            auto_create_schema=flag in {"1", "true", "yes", "on"},
        )
