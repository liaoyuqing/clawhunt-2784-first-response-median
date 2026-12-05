"""把两个接口的真实响应落盘成证据文件（PostgreSQL 16 库 + 构造数据，不起网络监听）。

前置：DATABASE_URL 指向已执行 alembic upgrade head 的 PostgreSQL 16 库。
"""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.clock import ControllableClock  # noqa: E402
from app.config import Settings  # noqa: E402
from app.db import build_engine, build_session_factory  # noqa: E402
from app.demo_data import ANALYSIS_TIME, build_demo_dataset, reset_demo_dataset  # noqa: E402
from app.main import create_app  # noqa: E402

STATS_PATH = "/api/v1/requirements/response-stats"
DASHBOARD_PATH = "/api/v1/dashboard/metrics/requirement-response"
EVIDENCE_DIR = PROJECT_ROOT / "docs" / "evidence"


async def fetch(app, path: str) -> dict[str, object]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://demo.test") as client:
        response = await client.get(path)
        response.raise_for_status()
        return response.json()


def write_json(name: str, payload: object) -> Path:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    path = EVIDENCE_DIR / name
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def main() -> int:
    settings = Settings.from_env()
    engine = build_engine(settings.database_url)
    session_factory = build_session_factory(engine)
    clock = ControllableClock(ANALYSIS_TIME)
    with session_factory() as session:
        reset_demo_dataset(session)
        build_demo_dataset(session, clock)

    app = create_app(
        settings=settings,
        clock=clock,
        session_factory=session_factory,
    )

    stats = asyncio.run(fetch(app, STATS_PATH))
    dashboard = asyncio.run(fetch(app, DASHBOARD_PATH))

    shared = [
        "as_of",
        "window",
        "requirement_total",
        "responded_count",
        "pending_count",
        "first_response_median_hours",
        "over_24h_count",
        "response_samples_hours",
        "pending_breakdown",
    ]
    consistent = all(stats[key] == dashboard[key] for key in shared)

    write_json("ac1-stats.json", stats)
    write_json("ac1-dashboard.json", dashboard)
    comparison = {
        "shared_keys": shared,
        "consistent": consistent,
        "median_hours_stats": stats["first_response_median_hours"],
        "median_hours_dashboard": dashboard["first_response_median_hours"],
        "pending_count_stats": stats["pending_count"],
        "pending_count_dashboard": dashboard["pending_count"],
        "over_24h_count_stats": stats["over_24h_count"],
        "over_24h_count_dashboard": dashboard["over_24h_count"],
    }
    write_json("ac1-consistency.json", comparison)

    print(json.dumps(comparison, ensure_ascii=False, indent=2))
    return 0 if consistent and stats["first_response_median_hours"] == 4.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
