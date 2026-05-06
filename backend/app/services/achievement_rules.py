from __future__ import annotations

from datetime import datetime
from typing import List

from sqlalchemy.orm import Session
from sqlalchemy import func, case

from ..models import (
    Achievement,
    UserAchievement,
    UserLessonProgress,
    UserHistoryEvent,
    Block,
    Lesson,
)


# Простые “правила” выдачи достижений (MVP)
# Можно расширять/менять как угодно.
RULES = [
    ("A01", "completed_lessons", 1),
    ("A02", "completed_lessons", 3),
    ("A03", "completed_lessons", 5),
    ("A04", "completed_blocks", 1),
]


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


def _unlock(db: Session, user_id: int, a: Achievement) -> UserAchievement:
    ua = UserAchievement(
        user_id=user_id,
        achievement_id=a.id,
        unlocked_at=datetime.utcnow(),
    )
    db.add(ua)

    # Событие в историю
    db.add(
        UserHistoryEvent(
            user_id=user_id,
            event_type="achievement_unlocked",
            title=f"Получено достижение: {a.title}",
            detail=a.description or "",
            payload={"achievement_id": a.id, "code": a.code},
            created_at=datetime.utcnow(),
        )
    )
    return ua


def _completed_lessons_count(db: Session, user_id: int) -> int:
    return (
        db.query(UserLessonProgress)
        .filter(
            UserLessonProgress.user_id == user_id,
            UserLessonProgress.status == "completed",
        )
        .count()
    )


def _completed_blocks_count(db: Session, user_id: int) -> int:
    """
    Считает блоки, где ВСЕ уроки завершены пользователем.
    """
    # total lessons per block + completed lessons per block
    rows = (
        db.query(
            Block.id.label("block_id"),
            func.count(Lesson.id).label("total_lessons"),
            func.sum(
                case(
                    (UserLessonProgress.status == "completed", 1),
                    else_=0,
                )
            ).label("completed_lessons"),
        )
        .join(Lesson, Lesson.block_id == Block.id)
        .outerjoin(
            UserLessonProgress,
            (UserLessonProgress.lesson_id == Lesson.id)
            & (UserLessonProgress.user_id == user_id),
        )
        .group_by(Block.id)
        .all()
    )

    completed_blocks = 0
    for r in rows:
        total = int(r.total_lessons or 0)
        comp = int(r.completed_lessons or 0)
        if total > 0 and comp >= total:
            completed_blocks += 1
    return completed_blocks


def apply_achievement_rules(db: Session, user_id: int) -> List[Achievement]:
    """
    Проверяет правила и добавляет новые достижения (если нужно).
    Возвращает список Achievement, которые были выданы в этом вызове.
    """
    completed_lessons = _completed_lessons_count(db, user_id)
    completed_blocks = _completed_blocks_count(db, user_id)

    newly_unlocked: List[Achievement] = []

    for code, metric, threshold in RULES:
        if metric == "completed_lessons" and completed_lessons < threshold:
            continue
        if metric == "completed_blocks" and completed_blocks < threshold:
            continue

        a = db.query(Achievement).filter(Achievement.code == code).first()
        if not a:
            continue

        if _is_unlocked(db, user_id, a.id):
            continue

        _unlock(db, user_id, a)
        newly_unlocked.append(a)

    if newly_unlocked:
        db.commit()

    return newly_unlocked
