"""运行配置：全部来自环境变量，代码与仓库中不留连接串、口令与密钥。"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

DEFAULT_DATABASE_URL = "sqlite+pysqlite:///./var/demo.sqlite3"
DEFAULT_OVER_24_HOURS = 24.0


@dataclass(frozen=True, slots=True)
class Settings:
    """应用配置快照。数字阈值可用环境变量覆盖，不做代码内魔法数。"""

    database_url: str = DEFAULT_DATABASE_URL
    over24_threshold_hours: float = DEFAULT_OVER_24_HOURS
    auto_create_schema: bool = False

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Settings":
        source = os.environ if env is None else env
        raw_threshold = source.get("FIRST_RESPONSE_OVER24_HOURS", "").strip()
        threshold = float(raw_threshold) if raw_threshold else DEFAULT_OVER_24_HOURS
        flag = source.get("AUTO_CREATE_SCHEMA", "").strip().lower()
        url = source.get("DATABASE_URL", "").strip() or DEFAULT_DATABASE_URL
        return cls(
            database_url=url,
            over24_threshold_hours=threshold,
            auto_create_schema=flag in {"1", "true", "yes", "on"},
        )
