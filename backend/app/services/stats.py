from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from ..models import Task, TaskAttempt, UserAchievement, UserLessonProgress


@dataclass(frozen=True)
class UserStats:
    completed_lessons: int = 0
    solved_tasks: int = 0
    attempts: int = 0
    correct_attempts: int = 0
    achievements_count: int = 0

    @property
    def accuracy_pct(self) -> int:
        return int((self.correct_attempts / self.attempts) * 100) if self.attempts else 0


def aggregate_user_stats(db: Session, user_ids: list[int]) -> dict[int, UserStats]:
    if not user_ids:
        return {}

    stats = {user_id: UserStats() for user_id in user_ids}

    completed = dict(
        db.query(UserLessonProgress.user_id, func.count(UserLessonProgress.id))
        .filter(UserLessonProgress.user_id.in_(user_ids), UserLessonProgress.status == "completed")
        .group_by(UserLessonProgress.user_id)
        .all()
    )
    solved = dict(
        db.query(TaskAttempt.user_id, func.count(func.distinct(TaskAttempt.task_id)))
        .filter(TaskAttempt.user_id.in_(user_ids), TaskAttempt.is_correct == True)
        .group_by(TaskAttempt.user_id)
        .all()
    )
    attempts_rows = {
        row.user_id: (int(row.attempts or 0), int(row.correct_attempts or 0))
        for row in (
            db.query(
                TaskAttempt.user_id.label("user_id"),
                func.count(TaskAttempt.id).label("attempts"),
                func.sum(case((TaskAttempt.is_correct == True, 1), else_=0)).label("correct_attempts"),
            )
            .filter(TaskAttempt.user_id.in_(user_ids))
            .group_by(TaskAttempt.user_id)
            .all()
        )
    }
    achievements = dict(
        db.query(UserAchievement.user_id, func.count(UserAchievement.id))
        .filter(UserAchievement.user_id.in_(user_ids))
        .group_by(UserAchievement.user_id)
        .all()
    )

    for user_id in user_ids:
        attempts, correct_attempts = attempts_rows.get(user_id, (0, 0))
        stats[user_id] = UserStats(
            completed_lessons=int(completed.get(user_id, 0) or 0),
            solved_tasks=int(solved.get(user_id, 0) or 0),
            attempts=attempts,
            correct_attempts=correct_attempts,
            achievements_count=int(achievements.get(user_id, 0) or 0),
        )

    return stats


@dataclass(frozen=True)
class TopicStats:
    topic: str
    attempts: int
    correct: int
    solved_tasks: int

    @property
    def accuracy_pct(self) -> int:
        return int((self.correct / self.attempts) * 100) if self.attempts else 0


def aggregate_topic_stats(db: Session, user_ids: list[int]) -> list[TopicStats]:
    if not user_ids:
        return []

    rows = (
        db.query(
            Task.topic.label("topic"),
            func.count(TaskAttempt.id).label("attempts"),
            func.sum(case((TaskAttempt.is_correct == True, 1), else_=0)).label("correct"),
            func.count(func.distinct(case((TaskAttempt.is_correct == True, TaskAttempt.task_id)))).label("solved_tasks"),
        )
        .join(Task, Task.id == TaskAttempt.task_id)
        .filter(TaskAttempt.user_id.in_(user_ids))
        .group_by(Task.topic)
        .all()
    )
    return [
        TopicStats(
            topic=row.topic,
            attempts=int(row.attempts or 0),
            correct=int(row.correct or 0),
            solved_tasks=int(row.solved_tasks or 0),
        )
        for row in rows
    ]
