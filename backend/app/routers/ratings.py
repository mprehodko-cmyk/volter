from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import TaskAttempt, User, UserAchievement, UserLessonProgress
from ..schemas_rating import LeaderboardItem, LeaderboardResponse, RatingSummary

router = APIRouter()


def _completed_lessons(db: Session, user_id: int) -> int:
    return (
        db.query(UserLessonProgress)
        .filter(UserLessonProgress.user_id == user_id, UserLessonProgress.status == "completed")
        .count()
    )


def _solved_tasks(db: Session, user_id: int) -> int:
    return (
        db.query(TaskAttempt.task_id)
        .filter(TaskAttempt.user_id == user_id, TaskAttempt.is_correct == True)
        .distinct()
        .count()
    )


def _achievements_count(db: Session, user_id: int) -> int:
    return db.query(UserAchievement).filter(UserAchievement.user_id == user_id).count()


def _leaderboard_item(db: Session, user: User, rank: int) -> LeaderboardItem:
    return LeaderboardItem(
        rank=rank,
        user_id=user.id,
        fullname=user.fullname,
        class_name=user.class_name,
        total_points=user.total_points,
        completed_lessons=_completed_lessons(db, user.id),
        solved_tasks=_solved_tasks(db, user.id),
        achievements_count=_achievements_count(db, user.id),
        current_streak=user.current_streak,
    )


def _rank_for_user(users: list[User], user_id: int) -> int | None:
    for idx, user in enumerate(users, start=1):
        if user.id == user_id:
            return idx
    return None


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

    return RatingSummary(
        total_points=user.total_points,
        class_rank=_rank_for_user(class_users, user.id),
        global_rank=_rank_for_user(global_users, user.id),
        completed_lessons=_completed_lessons(db, user.id),
        solved_tasks=_solved_tasks(db, user.id),
        achievements_count=_achievements_count(db, user.id),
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
    users = (
        db.query(User)
        .filter(User.class_name == user.class_name)
        .order_by(User.total_points.desc(), User.id.asc())
        .limit(limit)
        .all()
    )
    full_rank_users = (
        db.query(User)
        .filter(User.class_name == user.class_name)
        .order_by(User.total_points.desc(), User.id.asc())
        .all()
    )
    return LeaderboardResponse(
        scope=f"class:{user.class_name}",
        current_user_rank=_rank_for_user(full_rank_users, user.id),
        items=[_leaderboard_item(db, row, rank) for rank, row in enumerate(users, start=1)],
    )


@router.get("/global", response_model=LeaderboardResponse)
def global_leaderboard(
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    users = db.query(User).order_by(User.total_points.desc(), User.id.asc()).limit(limit).all()
    full_rank_users = db.query(User).order_by(User.total_points.desc(), User.id.asc()).all()
    return LeaderboardResponse(
        scope="global",
        current_user_rank=_rank_for_user(full_rank_users, user.id),
        items=[_leaderboard_item(db, row, rank) for rank, row in enumerate(users, start=1)],
    )

