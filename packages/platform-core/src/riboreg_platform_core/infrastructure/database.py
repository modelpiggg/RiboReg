"""SQLite connection/session management and backup primitives for P0."""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from riboreg_platform_core.infrastructure.models import Base


def database_path() -> Path:
    configured = os.environ.get("RIBOREG_DATABASE_PATH")
    path = Path(configured) if configured else Path(__file__).resolve().parents[5] / "runtime-data" / "riboreg.db"
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def make_engine(path: Path | None = None) -> Engine:
    db_path = (path or database_path()).resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 5.0},
        pool_pre_ping=True,
    )

    @event.listens_for(engine, "connect")
    def configure_sqlite(dbapi_connection: sqlite3.Connection, _record: object) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

    with engine.connect() as conn:
        conn.exec_driver_sql("PRAGMA journal_mode=WAL")
    return engine


def create_schema(engine: Engine) -> None:
    Base.metadata.create_all(engine)


def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


@contextmanager
def transaction(sessions: sessionmaker[Session]) -> Iterator[Session]:
    """One short transaction per request/job database operation."""
    with sessions.begin() as session:
        yield session


@contextmanager
def immediate_transaction(sessions: sessionmaker[Session]) -> Iterator[Session]:
    """Serialize read-modify-write quota checks against concurrent SQLite writers."""
    session = sessions()
    try:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def backup_database(engine: Engine, destination: Path) -> Path:
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = engine.raw_connection()
    target = sqlite3.connect(destination)
    try:
        source.driver_connection.backup(target)
        result = target.execute("PRAGMA integrity_check").fetchone()
        if not result or result[0] != "ok":
            raise sqlite3.DatabaseError("SQLite backup integrity check failed")
    finally:
        target.close()
        source.close()
    return destination


def restore_database(backup: Path, destination: Path) -> None:
    backup, destination = backup.resolve(), destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(backup)
    target = sqlite3.connect(destination)
    try:
        source.backup(target)
        result = target.execute("PRAGMA integrity_check").fetchone()
        if not result or result[0] != "ok":
            raise sqlite3.DatabaseError("SQLite restore integrity check failed")
    finally:
        target.close()
        source.close()
