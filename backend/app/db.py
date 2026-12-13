"""SQLite engine: WAL, foreign_keys=ON, busy_timeout, BEGIN IMMEDIATE."""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import NullPool
from sqlalchemy.types import TypeDecorator

from app.config import get_settings

logger = logging.getLogger("boyarskiy.db")


class UTCDateTime(TypeDecorator):
    """Store datetimes as UTC and always return timezone-aware values."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        from datetime import timezone

        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        from datetime import timezone

        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class Base(DeclarativeBase):
    pass


def _py_lower(value):
    if isinstance(value, str):
        return value.casefold()
    return value


def ensure_sqlite_parent(url: str) -> None:
    if not url.startswith("sqlite") or ":memory:" in url:
        return
    raw = url.split("sqlite:///", 1)[-1]
    if not raw or raw.startswith(":memory:"):
        return
    path = Path(raw)
    if not path.is_absolute():
        path = Path.cwd() / path
    path.parent.mkdir(parents=True, exist_ok=True)


def _make_engine():
    settings = get_settings()
    url = settings.database_url
    connect_args = {}
    kwargs = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        kwargs["poolclass"] = NullPool
    engine = create_engine(url, connect_args=connect_args, **kwargs)

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_connection, connection_record):
        if engine.dialect.name != "sqlite":
            return
        # SQLAlchemy emits BEGIN itself; autocommit at the DBAPI layer lets us
        # use BEGIN IMMEDIATE so writers queue instead of overlapping reads.
        dbapi_connection.isolation_level = None
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.fetchone()
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()
        dbapi_connection.create_function("py_lower", 1, _py_lower)

    @event.listens_for(engine, "begin")
    def _on_begin(conn):
        if conn.dialect.name == "sqlite":
            conn.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=True, autocommit=False, expire_on_commit=False)


def init_db() -> None:
    """Create tables and seed an empty database. Safe to call on every startup."""
    settings = get_settings()
    if settings.environment == "production":
        if settings.secret_key in {"", "dev-insecure-change-me"} or len(settings.secret_key) < 16:
            raise RuntimeError("В production задайте надёжный SECRET_KEY")
    ensure_sqlite_parent(settings.database_url)
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    from app.services.seed import seed_all

    db = SessionLocal()
    try:
        inserted = seed_all(db)
        db.commit()
        if inserted:
            logger.info("catalog seed inserted %s products", inserted)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
