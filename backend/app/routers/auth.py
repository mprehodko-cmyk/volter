from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session

from ..auth import (
    clear_session_cookie,
    get_current_user,
    revoke_all_user_sessions,
    revoke_current_session,
    set_session_cookie,
)
from ..db import get_db
from ..models import User
from ..schemas import LoginIn, RegisterIn, UserOut
from ..security import hash_password, verify_password

router = APIRouter()


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        login=user.login,
        fullname=user.fullname,
        class_name=user.class_name,
        birthdate=user.birthdate,
        role=user.role,
        total_points=user.total_points,
        current_streak=user.current_streak,
        best_streak=user.best_streak,
    )


@router.get("/check-login")
def check_login(login: str = Query(min_length=3, max_length=64), db: Session = Depends(get_db)):
    exists = db.query(User).filter(User.login == login).first() is not None
    return {"available": not exists}


@router.post("/register", response_model=UserOut)
def register(payload: RegisterIn, request: Request, resp: Response, db: Session = Depends(get_db)):
    login = payload.login.strip()

    if db.query(User).filter(User.login == login).first():
        raise HTTPException(status_code=409, detail="Login already exists")

    user = User(
        login=login,
        password_hash=hash_password(payload.password),
        fullname=payload.fullname.strip(),
        class_name=payload.class_name.strip(),
        birthdate=payload.birthdate,
        role=payload.role,                 
        registered=datetime.utcnow(),
        last_login=None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    set_session_cookie(resp, user, db, request)
    return _user_out(user)


@router.post("/login", response_model=UserOut)
def login(payload: LoginIn, request: Request, resp: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.login == payload.login.strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid login or password")

    user.last_login = datetime.utcnow()
    db.commit()

    set_session_cookie(resp, user, db, request)
    return _user_out(user)


@router.post("/logout")
def logout(request: Request, resp: Response, db: Session = Depends(get_db)):
    revoke_current_session(request, db)
    clear_session_cookie(resp)
    return {"ok": True}


@router.post("/logout-all")
def logout_all(request: Request, resp: Response, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    revoked = revoke_all_user_sessions(db, user.id)
    clear_session_cookie(resp)
    return {"ok": True, "revoked": revoked}
