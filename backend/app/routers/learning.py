from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import (
    Achievement,
    Block,
    Lesson,
    UserAchievement,
    UserHistoryEvent,
    UserLessonProgress,
)
from ..schemas_actions import (
    ActionResult,
    BlockWithProgress,
    LessonProgressOut,
    LessonWithProgress,
    UpdateLessonProgressIn,
)
from ..schemas_content import AchievementItem, LearningRecentItem, LearningSummary
from ..services.achievement_rules import apply_achievement_rules
from ..services.activity import add_daily_activity

router = APIRouter()


@router.get("/summary", response_model=LearningSummary)
def learning_summary(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)

    events = (
        db.query(UserHistoryEvent)
        .filter(UserHistoryEvent.user_id == user.id)
        .order_by(UserHistoryEvent.created_at.desc())
        .limit(3)
        .all()
    )

    recent = [
        LearningRecentItem(
            title=f"Последний блок изучения {idx}",
            lesson_topic=e.title.replace("Завершён ", "").strip(),
            brief=e.detail.replace("Краткая инфо:", "").strip() if e.detail else "",
        )
        for idx, e in enumerate(events, start=1)
    ]

    return LearningSummary(
        recent=recent,
        purpose=[
            "Прокачать базу по темам и видеть личный прогресс",
            "Решать интерактивные задания с мгновенной проверкой",
            "Получать достижения, очки и рекомендации по сложности",
        ],
    )


@router.get("/blocks/{block_id}", response_model=BlockWithProgress)
def block_with_progress(block_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)

    block = db.query(Block).filter(Block.id == block_id).first()
    if not block:
        raise HTTPException(status_code=404, detail="Block not found")

    lessons = (
        db.query(Lesson)
        .filter(Lesson.block_id == block.id)
        .order_by(Lesson.order_index.asc())
        .all()
    )
    progress_rows = (
        db.query(UserLessonProgress)
        .filter(
            UserLessonProgress.user_id == user.id,
            UserLessonProgress.lesson_id.in_([lesson.id for lesson in lessons] or [-1]),
        )
        .all()
    )
    progress_map = {row.lesson_id: row for row in progress_rows}

    out_lessons: list[LessonWithProgress] = []
    completed = 0
    for lesson in lessons:
        progress = progress_map.get(lesson.id)
        status = progress.status if progress else "not_started"
        progress_pct = progress.progress_pct if progress else 0
        completed_at = progress.completed_at if progress else None
        if status == "completed":
            completed += 1

        out_lessons.append(
            LessonWithProgress(
                id=lesson.id,
                title=lesson.title,
                summary=lesson.summary,
                video_url=lesson.video_url,
                duration_sec=lesson.duration_sec,
                difficulty=lesson.difficulty,
                topic=lesson.topic,
                order_index=lesson.order_index,
                status=status,
                progress_pct=progress_pct,
                completed_at=completed_at,
            )
        )

    total = len(out_lessons)
    return BlockWithProgress(
        block_id=block.id,
        code=block.code,
        title=block.title,
        description=block.description,
        order_index=block.order_index,
        total_lessons=total,
        completed_lessons=completed,
        progress_pct=int((completed / total) * 100) if total else 0,
        lessons=out_lessons,
    )


def _validate_status(status: str) -> str:
    allowed = {"not_started", "in_progress", "completed"}
    if status not in allowed:
        raise HTTPException(status_code=422, detail="Invalid status")
    return status


def _get_lesson_or_404(db: Session, lesson_id: int) -> Lesson:
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    return lesson


def _get_or_create_progress(db: Session, user_id: int, lesson_id: int) -> UserLessonProgress:
    progress = (
        db.query(UserLessonProgress)
        .filter(UserLessonProgress.user_id == user_id, UserLessonProgress.lesson_id == lesson_id)
        .first()
    )
    if progress:
        return progress

    progress = UserLessonProgress(
        user_id=user_id,
        lesson_id=lesson_id,
        status="not_started",
        progress_pct=0,
        updated_at=datetime.utcnow(),
        completed_at=None,
    )
    db.add(progress)
    db.commit()
    db.refresh(progress)
    return progress


def _add_history(
    db: Session,
    user_id: int,
    event_type: str,
    title: str,
    detail: str = "",
    payload: dict | None = None,
) -> None:
    db.add(
        UserHistoryEvent(
            user_id=user_id,
            event_type=event_type,
            title=title,
            detail=detail or "",
            payload=payload,
            created_at=datetime.utcnow(),
        )
    )


def _to_achievement_item(achievement: Achievement, unlocked_at) -> AchievementItem:
    return AchievementItem(
        id=achievement.id,
        code=achievement.code,
        title=achievement.title,
        description=achievement.description,
        points=achievement.points,
        badge_text=achievement.badge_text,
        order_index=achievement.order_index,
        unlocked=True,
        unlocked_at=unlocked_at,
    )


def _fetch_unlocked_items(db: Session, user_id: int, achievements: list[Achievement]) -> list[AchievementItem]:
    if not achievements:
        return []
    ids = [achievement.id for achievement in achievements]
    rows = (
        db.query(UserAchievement)
        .filter(UserAchievement.user_id == user_id, UserAchievement.achievement_id.in_(ids))
        .all()
    )
    unlocked_at_by_id = {row.achievement_id: row.unlocked_at for row in rows}
    return [_to_achievement_item(a, unlocked_at_by_id.get(a.id)) for a in achievements]


@router.post("/lessons/{lesson_id}/start", response_model=ActionResult)
def start_lesson(lesson_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    lesson = _get_lesson_or_404(db, lesson_id)
    progress = _get_or_create_progress(db, user.id, lesson.id)

    if progress.status == "not_started":
        progress.status = "in_progress"
        progress.progress_pct = max(progress.progress_pct, 1)
        progress.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(progress)

        _add_history(
            db,
            user.id,
            "lesson_started",
            title=f"Начат {lesson.title}",
            detail=lesson.summary or "",
            payload={"lesson_id": lesson.id, "block_id": lesson.block_id},
        )
        db.commit()

    return ActionResult(
        progress=LessonProgressOut(
            lesson_id=lesson.id,
            status=progress.status,
            progress_pct=progress.progress_pct,
            updated_at=progress.updated_at,
            completed_at=progress.completed_at,
        ),
        unlocked_achievements=[],
    )


@router.post("/lessons/{lesson_id}/progress", response_model=ActionResult)
def update_progress(
    lesson_id: int,
    payload: UpdateLessonProgressIn,
    request: Request,
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    lesson = _get_lesson_or_404(db, lesson_id)
    progress = _get_or_create_progress(db, user.id, lesson.id)

    prev_status = progress.status
    prev_pct = progress.progress_pct
    prev_completed_at = progress.completed_at

    if payload.status is not None:
        progress.status = _validate_status(payload.status)
    if payload.progress_pct is not None:
        progress.progress_pct = int(payload.progress_pct)

    if progress.progress_pct >= 100:
        progress.progress_pct = 100
        progress.status = "completed"
    elif progress.progress_pct > 0 and progress.status == "not_started":
        progress.status = "in_progress"

    if progress.status == "completed" and progress.completed_at is None:
        progress.completed_at = datetime.utcnow()
    if progress.status != "completed":
        progress.completed_at = None

    progress.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(progress)

    changed = (
        progress.status != prev_status
        or progress.progress_pct != prev_pct
        or progress.completed_at != prev_completed_at
    )
    if changed:
        if progress.status == "completed" and prev_status != "completed":
            _add_history(
                db,
                user.id,
                "lesson_completed",
                title=f"Завершён {lesson.title}",
                detail=f"Краткая инфо: {lesson.summary or ''}".strip(),
                payload={"lesson_id": lesson.id, "block_id": lesson.block_id},
            )
            add_daily_activity(db, user, lessons_completed=1)
        else:
            _add_history(
                db,
                user.id,
                "lesson_progress",
                title=f"Прогресс по {lesson.title}",
                detail=f"Статус: {progress.status}, прогресс: {progress.progress_pct}%",
                payload={"lesson_id": lesson.id, "block_id": lesson.block_id},
            )
        db.commit()

    newly = apply_achievement_rules(db, user.id)
    unlocked_items = _fetch_unlocked_items(db, user.id, newly)

    return ActionResult(
        progress=LessonProgressOut(
            lesson_id=lesson.id,
            status=progress.status,
            progress_pct=progress.progress_pct,
            updated_at=progress.updated_at,
            completed_at=progress.completed_at,
        ),
        unlocked_achievements=unlocked_items,
    )


@router.post("/lessons/{lesson_id}/complete", response_model=ActionResult)
def complete_lesson(lesson_id: int, request: Request, db: Session = Depends(get_db)):
    return update_progress(
        lesson_id=lesson_id,
        payload=UpdateLessonProgressIn(status="completed", progress_pct=100),
        request=request,
        db=db,
    )
