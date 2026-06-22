from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from ..db import get_db
from ..auth import get_current_user
from ..models import UserHistoryEvent
from ..schemas_content import HistoryItem, HistoryResponse

router = APIRouter()


@router.get("", response_model=HistoryResponse)
def history(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)

    events = (
        db.query(UserHistoryEvent)
        .filter(UserHistoryEvent.user_id == user.id)
        .order_by(UserHistoryEvent.created_at.desc())
        .limit(20)
        .all()
    )

    return HistoryResponse(
        items=[
            HistoryItem(
                id=e.id,
                event_type=e.event_type,
                title=e.title,
                detail=e.detail,
                created_at=e.created_at,
            )
            for e in events
        ]
    )
