from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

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
    if settings.is_prod and settings.auto_create_schema:
        raise RuntimeError("AUTO_CREATE_SCHEMA must be disabled in prod; run Alembic migrations instead")
    if settings.is_prod and (settings.seed_test_users or settings.seed_content):
        raise RuntimeError("SEED_TEST_USERS and SEED_CONTENT must be disabled in prod")

    if settings.auto_create_schema:
        Base.metadata.create_all(bind=engine)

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
