from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from pathlib import Path
from typing import Generator

from .config import settings
from .models import Base
from .seed import seed_test_users
from .seed_content import seed_content


def _ensure_sqlite_dir(db_url: str) -> None:
    if db_url.startswith("sqlite:///"):
        path_part = db_url.removeprefix("sqlite:///")
        db_path = Path(path_part).resolve()
        db_path.parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir(settings.db_url)

connect_args = {"check_same_thread": False} if settings.db_url.startswith("sqlite") else {}
engine = create_engine(
    settings.db_url,
    future=True,
    connect_args=connect_args,
    echo=settings.db_echo,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def init_db() -> None:
    """
    Для MVP оставляем create_all.
    В проде лучше перейти на Alembic миграции, но это не блокирует твою разработку сейчас.
    """
    if settings.auto_create_schema:
        Base.metadata.create_all(bind=engine)

    # seeds — обычно только dev
    with SessionLocal() as db:
        if settings.seed_test_users:
            seed_test_users(db)
        if settings.seed_content:
            seed_content(db)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
