"""pytest 夹具：真实 PostgreSQL 16 测试库（Alembic 迁移建表）、可控时钟与构造数据。

测试库连接串从环境变量 TEST_DATABASE_URL 读取（缺省回退 DATABASE_URL）：
为空或不是 PostgreSQL 连接串时直接终止本次运行（returncode=3），绝不回落 SQLite。
表结构只由 `alembic upgrade head` 创建，不使用 Base.metadata.create_all。
"""
from __future__ import annotations

import asyncio
import os
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[1]
POSTGRES_PREFIXES = ("postgresql://", "postgresql+psycopg://", "postgresql+psycopg2://")


def resolve_test_database_url() -> str:
    """取测试库连接串；缺失或非 PostgreSQL 直接报错退出。"""
    raw = (os.environ.get("TEST_DATABASE_URL") or os.environ.get("DATABASE_URL") or "").strip()
    if not raw:
        pytest.exit(
            "需要 PostgreSQL 16 测试库：请设置 TEST_DATABASE_URL（或 DATABASE_URL）",
            returncode=3,
        )
    if not raw.startswith(POSTGRES_PREFIXES):
        pytest.exit(
            "拒绝在非 PostgreSQL 环境运行测试：连接串必须以 postgresql 开头，绝不回落 SQLite",
            returncode=3,
        )
    return raw


TEST_DATABASE_URL = resolve_test_database_url()
os.environ["DATABASE_URL"] = TEST_DATABASE_URL

from app.clock import ControllableClock  # noqa: E402
from app.config import Settings  # noqa: E402
from app.db import build_session_factory  # noqa: E402
from app.demo_data import ANALYSIS_TIME, DemoDataset, build_demo_dataset  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="session")
def database_url() -> str:
    return TEST_DATABASE_URL


@pytest.fixture(scope="session")
def migrated_database(database_url: str) -> Iterator[str]:
    """清空 public schema 后用 Alembic 迁移到 head，测试库与生产同一条迁移链。"""
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.begin() as connection:
            connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
        alembic_cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
        alembic_cfg.set_main_option("script_location", str(PROJECT_ROOT / "migrations"))
        alembic_cfg.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
        command.upgrade(alembic_cfg, "head")
    finally:
        engine.dispose()
    yield database_url


@pytest.fixture()
def engine(migrated_database: str) -> Iterator[Engine]:
    """每个用例一条 PG 连接池，用例结束后清空两张表。"""
    engine = create_engine(migrated_database, pool_pre_ping=True)
    try:
        yield engine
    finally:
        with engine.begin() as connection:
            connection.execute(
                text("TRUNCATE TABLE contact_records, requirements RESTART IDENTITY CASCADE")
            )
        engine.dispose()


@pytest.fixture()
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return build_session_factory(engine)


@pytest.fixture()
def session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def clock() -> ControllableClock:
    """可控时钟夹具：初始停在分析时刻，测试可任意拨动。"""
    return ControllableClock(ANALYSIS_TIME)


@pytest.fixture()
def dataset(session_factory: sessionmaker[Session], clock: ControllableClock) -> DemoDataset:
    """写入 6 条构造需求与联系记录，写完后时钟停在分析时刻。"""
    with session_factory() as seeding_session:
        return build_demo_dataset(seeding_session, clock)


@pytest.fixture()
def app(session_factory: sessionmaker[Session], clock: ControllableClock) -> FastAPI:
    return create_app(
        settings=Settings(database_url=TEST_DATABASE_URL),
        clock=clock,
        session_factory=session_factory,
    )


class SyncASGITransport(httpx.BaseTransport):
    """把 httpx 的 ASGI 传输包成同步传输，让同步 Client 直连应用、不起真实监听。"""

    def __init__(self, app: FastAPI) -> None:
        self._transport = httpx.ASGITransport(app=app)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        async def _call() -> tuple[int, list[tuple[bytes, bytes]], bytes]:
            response = await self._transport.handle_async_request(request)
            body = await response.aread()
            return response.status_code, list(response.headers.raw), body

        status_code, raw_headers, body = asyncio.run(_call())
        return httpx.Response(
            status_code, headers=raw_headers, content=body, request=request
        )


@pytest.fixture()
def client(app: FastAPI) -> Iterator[httpx.Client]:
    """httpx 同步客户端直连 ASGI 应用，所有请求都在进程内完成。"""
    transport = SyncASGITransport(app=app)
    client = httpx.Client(transport=transport, base_url="http://demo.test")
    try:
        yield client
    finally:
        client.close()
