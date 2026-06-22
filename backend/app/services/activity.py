from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy.orm import Session

from ..models import User, UserDailyActivity


def add_daily_activity(
    db: Session,
    user: User,
    *,
    points: int = 0,
    tasks_completed: int = 0,
    lessons_completed: int = 0,
    activity_date: date | None = None,
) -> UserDailyActivity:
    today = activity_date or date.today()
    row = (
        db.query(UserDailyActivity)
        .filter(UserDailyActivity.user_id == user.id, UserDailyActivity.activity_date == today)
        .first()
    )
    if not row:
        row = UserDailyActivity(
            user_id=user.id,
            activity_date=today,
            points_earned=0,
            tasks_completed=0,
            lessons_completed=0,
        )
        db.add(row)

    row.points_earned += max(points, 0)
    row.tasks_completed += max(tasks_completed, 0)
    row.lessons_completed += max(lessons_completed, 0)

    if user.last_activity_date != today:
        if user.last_activity_date == today - timedelta(days=1):
            user.current_streak += 1
        else:
            user.current_streak = 1
        user.best_streak = max(user.best_streak, user.current_streak)
        user.last_activity_date = today

    return row

