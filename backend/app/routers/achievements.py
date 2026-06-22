from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from sqlalchemy import and_

from ..db import get_db
from ..auth import get_current_user
from ..models import Achievement, UserAchievement
from ..schemas_content import AchievementItem, AchievementsResponse

router = APIRouter()


@router.get("", response_model=AchievementsResponse)
def list_achievements(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)

    achievements = db.query(Achievement).order_by(Achievement.order_index.asc()).all()
    ua = db.query(UserAchievement).filter(UserAchievement.user_id == user.id).all()
    unlocked_map = {x.achievement_id: x.unlocked_at for x in ua}

    items = []
    last = None
    for a in achievements:
        unlocked_at = unlocked_map.get(a.id)
        item = AchievementItem(
            id=a.id,
            code=a.code,
            title=a.title,
            description=a.description,
            points=a.points,
            badge_text=a.badge_text,
            order_index=a.order_index,
            unlocked=unlocked_at is not None,
            unlocked_at=unlocked_at,
        )
        items.append(item)

        if unlocked_at is not None:
            if (last is None) or (last.unlocked_at is None) or (unlocked_at > last.unlocked_at):
                last = item

    total = len(items)
    unlocked = sum(1 for x in items if x.unlocked)
    progress_pct = int((unlocked / total) * 100) if total else 0

    return AchievementsResponse(
        total=total,
        unlocked=unlocked,
        progress_pct=progress_pct,
        last_unlocked=last,
        items=items,
    )
