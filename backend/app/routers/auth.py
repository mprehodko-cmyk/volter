from fastapi import APIRouter, Depends, Response, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import datetime

from ..db import get_db
from ..models import User
from ..schemas import RegisterIn, LoginIn, UserOut
from ..security import hash_password, verify_password
from ..auth import set_session_cookie, clear_session_cookie

router = APIRouter()


@router.get("/check-login")
def check_login(login: str = Query(min_length=3, max_length=64), db: Session = Depends(get_db)):
    exists = db.query(User).filter(User.login == login).first() is not None
    return {"available": not exists}


@router.post("/register", response_model=UserOut)
def register(payload: RegisterIn, resp: Response, db: Session = Depends(get_db)):
    login = payload.login.strip()

    if db.query(User).filter(User.login == login).first():
        raise HTTPException(status_code=409, detail="Login already exists")

    user = User(
        login=login,
        password_hash=hash_password(payload.password),
        fullname=payload.fullname.strip(),
        class_name=payload.class_name.strip(),
        birthdate=payload.birthdate,
        registered=datetime.utcnow(),
        last_login=None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    set_session_cookie(resp, user.id)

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


@router.post("/login", response_model=UserOut)
def login(payload: LoginIn, resp: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.login == payload.login.strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid login or password")

    user.last_login = datetime.utcnow()
    db.commit()

    set_session_cookie(resp, user.id)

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


@router.post("/logout")
def logout(resp: Response):
    clear_session_cookie(resp)
    return {"ok": True}
