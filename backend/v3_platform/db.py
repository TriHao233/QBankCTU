"""SQLAlchemy 2.x + psycopg 3 Database Engine, Session Factory, and Unit of Work."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from v3_platform.config import get_v3_settings


class Base(DeclarativeBase):
    pass


_ENGINE: Engine | None = None
_SESSION_FACTORY: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _ENGINE
    if _ENGINE is None:
        cfg = get_v3_settings()
        _ENGINE = create_engine(
            cfg.sqlalchemy_dsn,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=10,
            pool_recycle=1800,
            future=True,
        )
    return _ENGINE


def reset_engine() -> None:
    global _ENGINE, _SESSION_FACTORY
    if _ENGINE is not None:
        _ENGINE.dispose()
    _ENGINE = None
    _SESSION_FACTORY = None


def get_session_factory() -> sessionmaker[Session]:
    global _SESSION_FACTORY
    if _SESSION_FACTORY is None:
        _SESSION_FACTORY = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
    return _SESSION_FACTORY


@contextmanager
def unit_of_work() -> Iterator[Session]:
    """Explicit Unit of Work boundary: commits on clean exit, rolls back on exception."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db_session() -> Iterator[Session]:
    """FastAPI dependency yielding a transactional session per request."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def check_db_ready() -> dict[str, object]:
    """Readiness probe verifying PostgreSQL connectivity and pgvector extension availability."""
    with get_engine().connect() as conn:
        conn.execute(text("SELECT 1"))
        vec_ext = conn.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")).scalar()
        return {"database": "ready", "pgvector_version": str(vec_ext) if vec_ext else None}
