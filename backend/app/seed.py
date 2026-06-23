from __future__ import annotations

from sqlalchemy.orm import Session
from datetime import datetime, date, timezone

from .models import User
from .security import hash_password


TEST_USERS = [
    {
        "login": "user1",
        "password": "123456",
        "fullname": "Иванов Иван Иванович",
        "class": "10",
        "birthdate": "2007-05-15",
        "registered": "2024-01-15T10:30:00.000Z",
    },
    {
        "login": "user2",
        "password": "password",
        "fullname": "Петров Петр Петрович",
        "class": "9",
        "birthdate": "2008-08-22",
        "registered": "2024-01-20T14:45:00.000Z",
    },
    {
        "login": "admin",
        "password": "admin123",
        "fullname": "Сидоров Алексей Сергеевич",
        "class": "11",
        "birthdate": "2006-11-30",
        "registered": "2024-01-10T09:15:00.000Z",
    },
    {
        "login": "teacher",
        "password": "teacher123",
        "fullname": "Кузнецова Мария Сергеевна",
        "class": "10",
        "birthdate": "1988-03-12",
        "registered": "2024-01-12T11:00:00.000Z",
    },
]


def _parse_birthdate(s: str | None) -> date | None:
    if not s:
        return None
    return date.fromisoformat(s)


def _parse_registered(s: str | None) -> datetime:
    if not s:
        return datetime.utcnow()
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def seed_test_users(db: Session) -> None:
    for u in TEST_USERS:
        exists = db.query(User).filter(User.login == u["login"]).first()
        if exists:
            continue

        user = User(
            login=u["login"],
            password_hash=hash_password(u["password"]),
            fullname=u["fullname"],
            class_name=u["class"],
            role="admin" if u["login"] == "admin" else "teacher" if u["login"] == "teacher" else "student",
            birthdate=_parse_birthdate(u["birthdate"]),
            registered=_parse_registered(u["registered"]),
            last_login=None,
        )
        db.add(user)

    db.commit()
