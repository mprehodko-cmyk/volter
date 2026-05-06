from __future__ import annotations

from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from .models import Block, Lesson, Achievement, UserLessonProgress, UserAchievement, UserHistoryEvent, User


def seed_content(db: Session) -> None:
    # 1) Blocks (12 шт)
    if db.query(Block).count() == 0:
        blocks = []
        for i in range(1, 13):
            blocks.append(Block(
                code=f"B{i:02d}",
                title=f"БЛОК {i}",
                description=f"Демо-описание блока {i}.",
                order_index=i,
            ))
        db.add_all(blocks)
        db.commit()

    # 2) Lessons (по 3 на блок)
    if db.query(Lesson).count() == 0:
        blocks = db.query(Block).order_by(Block.order_index.asc()).all()
        lessons = []
        for b in blocks:
            for j in range(1, 4):
                lessons.append(Lesson(
                    block_id=b.id,
                    title=f"Урок {b.order_index}.{j}",
                    summary=f"Краткая инфа: демо-урок {b.order_index}.{j}.",
                    order_index=j,
                ))
        db.add_all(lessons)
        db.commit()

    # 3) Achievements (15 шт — как у тебя в сетке)
    if db.query(Achievement).count() == 0:
        ach = []
        for i in range(1, 16):
            ach.append(Achievement(
                code=f"A{i:02d}",
                title=f"Достижение {i}",
                description=f"Демо-описание достижения {i}.",
                points=10 * i,
                badge_text="Д",
                order_index=i,
            ))
        db.add_all(ach)
        db.commit()

    # 4) Демо данные пользователю: прогресс + история + несколько достижений
    users = db.query(User).all()
    lessons = db.query(Lesson).order_by(Lesson.id.asc()).all()
    achievements = db.query(Achievement).order_by(Achievement.order_index.asc()).all()

    for u in users:
        # если у пользователя еще нет истории — накидаем 3 события
        has_hist = db.query(UserHistoryEvent).filter(UserHistoryEvent.user_id == u.id).first() is not None
        if not has_hist and len(lessons) >= 3:
            now = datetime.utcnow()
            for k in range(3):
                ls = lessons[k]
                db.add(UserHistoryEvent(
                    user_id=u.id,
                    event_type="lesson_completed",
                    title=f"Завершён {ls.title}",
                    detail=f"КРАТКАЯ ИНФА: {ls.summary}",
                    payload={"lesson_id": ls.id},
                    created_at=now - timedelta(hours=3-k),
                ))

        # прогресс по первым 3 урокам
        for k in range(min(3, len(lessons))):
            ls = lessons[k]
            exists = db.query(UserLessonProgress).filter(
                UserLessonProgress.user_id == u.id,
                UserLessonProgress.lesson_id == ls.id
            ).first()
            if not exists:
                db.add(UserLessonProgress(
                    user_id=u.id,
                    lesson_id=ls.id,
                    status="completed",
                    progress_pct=100,
                    updated_at=datetime.utcnow(),
                    completed_at=datetime.utcnow(),
                ))

        # выдадим 2 достижения
        for k in range(min(2, len(achievements))):
            a = achievements[k]
            exists = db.query(UserAchievement).filter(
                UserAchievement.user_id == u.id,
                UserAchievement.achievement_id == a.id
            ).first()
            if not exists:
                db.add(UserAchievement(
                    user_id=u.id,
                    achievement_id=a.id,
                    unlocked_at=datetime.utcnow(),
                ))

    db.commit()
