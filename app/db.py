"""引擎与会话工厂。生产与测试都走 PostgreSQL 16。"""
from __future__ import annotations

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.models import Base


def build_engine(url: str) -> Engine:
    """按 PostgreSQL 16 连接串建引擎；开启预检，避免长连接被中间件断开后失效。"""
    return create_engine(url, pool_pre_ping=True)


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def create_schema(engine: Engine) -> None:
    Base.metadata.create_all(engine)
