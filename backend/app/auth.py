from __future__ import annotations

from itsdangerous import URLSafeSerializer, BadSignature
from fastapi import Request, Response, HTTPException
from sqlalchemy.orm import Session

from .config import settings
from .models import User


_serializer = URLSafeSerializer(settings.secret_key, salt="papirus-session")


def set_session_cookie(resp: Response, user_id: int) -> None:
    token = _serializer.dumps({"uid": user_id})

    resp.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,  # lax для dev, none для кросс-сайта + HTTPS
        path="/",
        max_age=60 * 60 * 24 * 7,  # 7 дней
    )


def clear_session_cookie(resp: Response) -> None:
    resp.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
    )


def get_current_user(request: Request, db: Session) -> User:
    raw = request.cookies.get(settings.session_cookie_name)
    if not raw:
        raise HTTPException(status_code=401, detail="Not authenticated")

    try:
        payload = _serializer.loads(raw)
        uid = int(payload.get("uid"))
    except (BadSignature, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid session")

    user = db.query(User).filter(User.id == uid).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user
