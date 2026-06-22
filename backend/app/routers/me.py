from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import UserOut
from ..auth import get_current_user

router = APIRouter()


@router.get("/me", response_model=UserOut)
def me(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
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
