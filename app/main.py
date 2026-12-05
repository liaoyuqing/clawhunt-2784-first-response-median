"""应用装配：create_app 负责注入配置、时钟与会话工厂。"""
from __future__ import annotations

from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

from app import __version__
from app.api import dashboard, requirements
from app.clock import Clock, SystemClock
from app.config import Settings
from app.db import build_engine, build_session_factory, create_schema


def create_app(
    settings: Settings | None = None,
    clock: Clock | None = None,
    session_factory: sessionmaker[Session] | None = None,
) -> FastAPI:
    """装配应用。测试传入 PostgreSQL 会话工厂与可控时钟，生产走环境变量配置。"""
    resolved_settings = settings or Settings.from_env()
    if session_factory is None:
        engine = build_engine(resolved_settings.database_url)
        if resolved_settings.auto_create_schema:
            create_schema(engine)
        session_factory = build_session_factory(engine)

    app = FastAPI(
        title="会员空间平台 · 需求首次响应统计",
        version=__version__,
        description="工单 2784 闭环三：需求首次响应时长中位数的统计核对。",
    )
    app.state.settings = resolved_settings
    app.state.clock = clock or SystemClock()
    app.state.session_factory = session_factory

    app.include_router(requirements.router)
    app.include_router(dashboard.router)

    @app.get("/healthz", tags=["ops"], summary="存活探针")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    return app


app = create_app()
