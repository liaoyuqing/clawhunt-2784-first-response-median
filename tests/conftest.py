"""pytest 夹具：SQLite 内存库、可控时钟、构造数据与 httpx 客户端。"""
from __future__ import annotations

import asyncio
from collections.abc import Iterator

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.clock import ControllableClock
from app.config import Settings
from app.db import build_session_factory, create_schema
from app.demo_data import ANALYSIS_TIME, DemoDataset, build_demo_dataset
from app.main import create_app

SQLITE_MEMORY_URL = "sqlite+pysqlite:///:memory:"


@pytest.fixture()
def engine() -> Iterator[Engine]:
    """内存库 + StaticPool：同一测试内多个会话看到同一份数据。"""
    engine = create_engine(
        SQLITE_MEMORY_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    create_schema(engine)
    try:
        yield engine
    finally:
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
        settings=Settings(database_url=SQLITE_MEMORY_URL),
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
