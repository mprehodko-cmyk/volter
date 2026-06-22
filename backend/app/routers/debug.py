from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User

router = APIRouter()


@router.get("/users-count")
def users_count(db: Session = Depends(get_db)):
    return {"count": db.query(User).count()}


@router.get("/users")
def users_list(db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.id.asc()).all()
    return [
        {
            "id": u.id,
            "login": u.login,
            "fullname": u.fullname,
            "class": u.class_name,
            "role": u.role,
            "total_points": u.total_points,
            "birthdate": u.birthdate.isoformat() if u.birthdate else None,
            "registered": u.registered.isoformat(),
            "last_login": u.last_login.isoformat() if u.last_login else None,
        }
        for u in users
    ]
