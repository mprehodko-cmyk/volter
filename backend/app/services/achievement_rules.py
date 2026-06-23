from __future__ import annotations

from datetime import datetime
from typing import Callable

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import (
    Achievement,
    Task,
    TaskAttempt,
    User,
    UserAchievement,
    UserDailyActivity,
    UserHistoryEvent,
    UserLessonProgress,
)


def _is_unlocked(db: Session, user_id: int, achievement_id: int) -> bool:
    return (
        db.query(UserAchievement)
        .filter(
            UserAchievement.user_id == user_id,
            UserAchievement.achievement_id == achievement_id,
        )
        .first()
        is not None
    )


def _unlock(db: Session, user_id: int, achievement: Achievement) -> None:
    db.add(
        UserAchievement(
            user_id=user_id,
            achievement_id=achievement.id,
            unlocked_at=datetime.utcnow(),
        )
    )
    db.add(
        UserHistoryEvent(
            user_id=user_id,
            event_type="achievement_unlocked",
            title=f"Получено достижение: {achievement.title}",
            detail=achievement.description or "",
            payload={"achievement_id": achievement.id, "code": achievement.code},
            created_at=datetime.utcnow(),
        )
    )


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


def _hard_tasks(db: Session, user_id: int) -> int:
    return (
        db.query(TaskAttempt.task_id)
        .join(Task, Task.id == TaskAttempt.task_id)
        .filter(TaskAttempt.user_id == user_id, TaskAttempt.is_correct == True, Task.difficulty == "hard")
        .distinct()
        .count()
    )


def _fast_tasks(db: Session, user_id: int) -> int:
    return (
        db.query(TaskAttempt.id)
        .join(Task, Task.id == TaskAttempt.task_id)
        .filter(
            TaskAttempt.user_id == user_id,
            TaskAttempt.is_correct == True,
            Task.time_limit_sec.isnot(None),
            TaskAttempt.time_spent_sec.isnot(None),
            TaskAttempt.time_spent_sec <= (Task.time_limit_sec / 2),
        )
        .count()
    )


def _active_days(db: Session, user_id: int) -> int:
    return db.query(UserDailyActivity).filter(UserDailyActivity.user_id == user_id).count()


def _total_points(db: Session, user_id: int) -> int:
    user = db.query(User).filter(User.id == user_id).first()
    return user.total_points if user else 0


def _class_rank(db: Session, user_id: int) -> int | None:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return None
    rows = (
        db.query(User.id, User.total_points)
        .filter(User.class_name == user.class_name)
        .order_by(User.total_points.desc(), User.id.asc())
        .all()
    )
    for idx, row in enumerate(rows, start=1):
        if row.id == user_id:
            return idx
    return None


def _class_rank_top_1(db: Session, user_id: int) -> int:
    return 1 if _class_rank(db, user_id) == 1 else 0


METRICS: dict[str, Callable[[Session, int], int]] = {
    "completed_lessons": _completed_lessons,
    "solved_tasks": _solved_tasks,
    "hard_tasks": _hard_tasks,
    "fast_tasks": _fast_tasks,
    "active_days": _active_days,
    "total_points": _total_points,
    "class_rank_top_1": _class_rank_top_1,
}


def apply_achievement_rules(db: Session, user_id: int) -> list[Achievement]:
    achievements = db.query(Achievement).order_by(Achievement.order_index.asc()).all()
    newly_unlocked: list[Achievement] = []
    metric_cache: dict[str, int] = {}

    for achievement in achievements:
        if _is_unlocked(db, user_id, achievement.id):
            continue

        metric = achievement.trigger_metric
        threshold = achievement.trigger_threshold
        if not metric or threshold is None:
            continue

        if metric not in metric_cache:
            metric_fn = METRICS.get(metric)
            metric_cache[metric] = metric_fn(db, user_id) if metric_fn else 0
        passed = metric_cache[metric] >= threshold

        if passed:
            _unlock(db, user_id, achievement)
            newly_unlocked.append(achievement)

    if newly_unlocked:
        db.commit()

    return newly_unlocked
