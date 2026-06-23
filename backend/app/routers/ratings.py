from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import User
from ..schemas_rating import LeaderboardItem, LeaderboardResponse, RatingSummary
from ..services.stats import aggregate_user_stats

router = APIRouter()


def _rank_for_user(users: list[User], user_id: int) -> int | None:
    for idx, user in enumerate(users, start=1):
        if user.id == user_id:
            return idx
    return None


def _leaderboard_items(db: Session, users: list[User]) -> list[LeaderboardItem]:
    stats_by_user = aggregate_user_stats(db, [user.id for user in users])
    items: list[LeaderboardItem] = []
    for rank, user in enumerate(users, start=1):
        stats = stats_by_user[user.id]
        items.append(
            LeaderboardItem(
                rank=rank,
                user_id=user.id,
                fullname=user.fullname,
                class_name=user.class_name,
                total_points=user.total_points,
                completed_lessons=stats.completed_lessons,
                solved_tasks=stats.solved_tasks,
                achievements_count=stats.achievements_count,
                current_streak=user.current_streak,
            )
        )
    return items


@router.get("/me", response_model=RatingSummary)
def my_rating(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    class_users = (
        db.query(User)
        .filter(User.class_name == user.class_name)
        .order_by(User.total_points.desc(), User.id.asc())
        .all()
    )
    global_users = db.query(User).order_by(User.total_points.desc(), User.id.asc()).all()
    stats = aggregate_user_stats(db, [user.id])[user.id]

    return RatingSummary(
        total_points=user.total_points,
        class_rank=_rank_for_user(class_users, user.id),
        global_rank=_rank_for_user(global_users, user.id),
        completed_lessons=stats.completed_lessons,
        solved_tasks=stats.solved_tasks,
        achievements_count=stats.achievements_count,
        current_streak=user.current_streak,
        best_streak=user.best_streak,
    )


@router.get("/class", response_model=LeaderboardResponse)
def class_leaderboard(
    request: Request,
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    full_rank_users = (
        db.query(User)
        .filter(User.class_name == user.class_name)
        .order_by(User.total_points.desc(), User.id.asc())
        .all()
    )
    users = full_rank_users[:limit]
    return LeaderboardResponse(
        scope=f"class:{user.class_name}",
        current_user_rank=_rank_for_user(full_rank_users, user.id),
        items=_leaderboard_items(db, users),
    )


@router.get("/global", response_model=LeaderboardResponse)
def global_leaderboard(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    full_rank_users = db.query(User).order_by(User.total_points.desc(), User.id.asc()).all()
    users = full_rank_users[:limit]
    return LeaderboardResponse(
        scope="global",
        current_user_rank=_rank_for_user(full_rank_users, user.id),
        items=_leaderboard_items(db, users),
    )
