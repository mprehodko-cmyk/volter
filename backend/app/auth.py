from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeSerializer
from sqlalchemy.orm import Session

from .config import settings
from .models import User, UserSession


_serializer = URLSafeSerializer(settings.secret_key, salt="volter-session")
_SESSION_TTL = timedelta(days=7)


def _client_ip(request: Request | None) -> str:
    if not request:
        return ""
    xff = request.headers.get("X-Forwarded-For")
    if xff:
        return xff.split(",")[0].strip()[:64]
    if request.client:
        return request.client.host[:64]
    return ""


def set_session_cookie(resp: Response, user: User, db: Session, request: Request | None = None) -> None:
    now = datetime.utcnow()
    token_id = uuid4().hex
    session = UserSession(
        token_id=token_id,
        user_id=user.id,
        user_agent=(request.headers.get("User-Agent", "")[:300] if request else ""),
        ip_address=_client_ip(request),
        created_at=now,
        expires_at=now + _SESSION_TTL,
        revoked_at=None,
    )
    db.add(session)
    db.commit()

    token = _serializer.dumps({"uid": user.id, "sid": token_id})
    resp.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
        max_age=int(_SESSION_TTL.total_seconds()),
    )


def clear_session_cookie(resp: Response) -> None:
    resp.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
    )


def revoke_current_session(request: Request, db: Session) -> None:
    raw = request.cookies.get(settings.session_cookie_name)
    if not raw:
        return
    try:
        payload = _serializer.loads(raw)
        token_id = str(payload.get("sid") or "")
    except (BadSignature, ValueError, TypeError):
        return
    if not token_id:
        return
    session = db.query(UserSession).filter(UserSession.token_id == token_id).first()
    if session and session.revoked_at is None:
        session.revoked_at = datetime.utcnow()
        db.commit()


def revoke_all_user_sessions(db: Session, user_id: int) -> int:
    now = datetime.utcnow()
    rows = (
        db.query(UserSession)
        .filter(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .all()
    )
    for row in rows:
        row.revoked_at = now
    if rows:
        db.commit()
    return len(rows)


def get_current_user(request: Request, db: Session) -> User:
    raw = request.cookies.get(settings.session_cookie_name)
    if not raw:
        raise HTTPException(status_code=401, detail="Not authenticated")

    try:
        payload = _serializer.loads(raw)
        uid = int(payload.get("uid"))
        token_id = str(payload.get("sid") or "")
    except (BadSignature, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Invalid session")

    if not token_id:
        raise HTTPException(status_code=401, detail="Invalid session")

    session = (
        db.query(UserSession)
        .filter(UserSession.token_id == token_id, UserSession.user_id == uid)
        .first()
    )
    now = datetime.utcnow()
    if not session or session.revoked_at is not None or session.expires_at <= now:
        raise HTTPException(status_code=401, detail="Session expired or revoked")

    user = db.query(User).filter(User.id == uid).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user
