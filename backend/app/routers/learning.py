from __future__ import annotations

from datetime import datetime
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, case

from ..db import get_db
from ..auth import get_current_user
from ..models import (
    Block,
    Lesson,
    UserLessonProgress,
    UserHistoryEvent,
    UserAchievement,
    Achievement,
)
from ..schemas_content import LearningSummary, LearningRecentItem, AchievementItem
from ..schemas_actions import (
    UpdateLessonProgressIn,
    LessonProgressOut,
    ActionResult,
    BlockWithProgress,
    LessonWithProgress,
)
from ..services.achievement_rules import apply_achievement_rules

router = APIRouter()


# ===========
# READ (как было) + полезные “view” эндпоинты под UI
# ===========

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

    recent = []
    for idx, e in enumerate(events, start=1):
        lesson_topic = e.title.replace("Завершён ", "").strip()
        recent.append(
            LearningRecentItem(
                title=f"ПОСЛЕДНИЙ БЛОК ИЗУЧЕНИЯ {idx}",
                lesson_topic=lesson_topic,
                brief=e.detail.replace("КРАТКАЯ ИНФА:", "").strip() if e.detail else "",
            )
        )

    purpose = [
        "Прокачать базу по темам и видеть личный прогресс",
        "Собирать историю обучения и достижения",
        "Дальше — тесты/задания и реальные блоки контента",
    ]

    return LearningSummary(recent=recent, purpose=purpose)


@router.get("/blocks/{block_id}", response_model=BlockWithProgress)
def block_with_progress(block_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)

    b = db.query(Block).filter(Block.id == block_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Block not found")

    lessons = (
        db.query(Lesson)
        .filter(Lesson.block_id == b.id)
        .order_by(Lesson.order_index.asc())
        .all()
    )

    progress_rows = (
        db.query(UserLessonProgress)
        .filter(UserLessonProgress.user_id == user.id, UserLessonProgress.lesson_id.in_([l.id for l in lessons]))
        .all()
    )
    prog_map = {p.lesson_id: p for p in progress_rows}

    out_lessons = []
    completed = 0

    for l in lessons:
        p = prog_map.get(l.id)
        status = p.status if p else "not_started"
        progress_pct = p.progress_pct if p else 0
        completed_at = p.completed_at if p else None

        if status == "completed":
            completed += 1

        out_lessons.append(
            LessonWithProgress(
                id=l.id,
                title=l.title,
                summary=l.summary,
                order_index=l.order_index,
                status=status,
                progress_pct=progress_pct,
                completed_at=completed_at,
            )
        )

    total = len(out_lessons)
    pct = int((completed / total) * 100) if total else 0

    return BlockWithProgress(
        block_id=b.id,
        code=b.code,
        title=b.title,
        description=b.description,
        order_index=b.order_index,
        total_lessons=total,
        completed_lessons=completed,
        progress_pct=pct,
        lessons=out_lessons,
    )


# ===========
# ACTIONS: прогресс по урокам + история + авто-достижения
# ===========

def _validate_status(status: str) -> str:
    allowed = {"not_started", "in_progress", "completed"}
    if status not in allowed:
        raise HTTPException(status_code=422, detail="Invalid status")
    return status


def _get_lesson_or_404(db: Session, lesson_id: int) -> Lesson:
    l = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not l:
        raise HTTPException(status_code=404, detail="Lesson not found")
    return l


def _get_or_create_progress(db: Session, user_id: int, lesson_id: int) -> UserLessonProgress:
    p = (
        db.query(UserLessonProgress)
        .filter(UserLessonProgress.user_id == user_id, UserLessonProgress.lesson_id == lesson_id)
        .first()
    )
    if p:
        return p

    p = UserLessonProgress(
        user_id=user_id,
        lesson_id=lesson_id,
        status="not_started",
        progress_pct=0,
        updated_at=datetime.utcnow(),
        completed_at=None,
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


def _add_history(db: Session, user_id: int, event_type: str, title: str, detail: str = "", payload: dict | None = None):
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


def _to_achievement_item(a: Achievement, unlocked_at) -> AchievementItem:
    return AchievementItem(
        id=a.id,
        code=a.code,
        title=a.title,
        description=a.description,
        points=a.points,
        badge_text=a.badge_text,
        order_index=a.order_index,
        unlocked=True,
        unlocked_at=unlocked_at,
    )


def _fetch_unlocked_items(db: Session, user_id: int, achievements: list[Achievement]) -> list[AchievementItem]:
    if not achievements:
        return []

    ids = [a.id for a in achievements]
    uas = (
        db.query(UserAchievement)
        .filter(UserAchievement.user_id == user_id, UserAchievement.achievement_id.in_(ids))
        .all()
    )
    ua_map = {x.achievement_id: x.unlocked_at for x in uas}

    items: list[AchievementItem] = []
    for a in achievements:
        items.append(_to_achievement_item(a, ua_map.get(a.id)))
    return items


@router.post("/lessons/{lesson_id}/start", response_model=ActionResult)
def start_lesson(lesson_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    lesson = _get_lesson_or_404(db, lesson_id)

    p = _get_or_create_progress(db, user.id, lesson.id)

    # idempotent: если уже started/completed — не плодим события
    prev_status = p.status
    if p.status == "not_started":
        p.status = "in_progress"
        if p.progress_pct == 0:
            p.progress_pct = 1
        p.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(p)

        _add_history(
            db,
            user.id,
            "lesson_started",
            title=f"Начат {lesson.title}",
            detail=lesson.summary or "",
            payload={"lesson_id": lesson.id, "block_id": lesson.block_id},
        )
        db.commit()

    # достижения при старте обычно не выдаём
    return ActionResult(
        progress=LessonProgressOut(
            lesson_id=lesson.id,
            status=p.status,
            progress_pct=p.progress_pct,
            updated_at=p.updated_at,
            completed_at=p.completed_at,
        ),
        unlocked_achievements=[],
    )


@router.post("/lessons/{lesson_id}/progress", response_model=ActionResult)
def update_progress(lesson_id: int, payload: UpdateLessonProgressIn, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    lesson = _get_lesson_or_404(db, lesson_id)

    p = _get_or_create_progress(db, user.id, lesson.id)

    prev_status = p.status
    prev_pct = p.progress_pct
    prev_completed_at = p.completed_at

    # применяем изменения
    if payload.status is not None:
        p.status = _validate_status(payload.status)

    if payload.progress_pct is not None:
        p.progress_pct = int(payload.progress_pct)

    # автологика статуса по процентам
    if p.progress_pct >= 100:
        p.progress_pct = 100
        p.status = "completed"
    elif p.progress_pct > 0 and p.status == "not_started":
        p.status = "in_progress"

    # completed_at
    if p.status == "completed" and p.completed_at is None:
        p.completed_at = datetime.utcnow()
    if p.status != "completed":
        p.completed_at = None

    p.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(p)

    # история: пишем событие только если реально что-то поменялось
    if (p.status != prev_status) or (p.progress_pct != prev_pct) or (p.completed_at != prev_completed_at):
        if p.status == "completed" and prev_status != "completed":
            _add_history(
                db,
                user.id,
                "lesson_completed",
                title=f"Завершён {lesson.title}",
                detail=f"КРАТКАЯ ИНФА: {lesson.summary or ''}".strip(),
                payload={"lesson_id": lesson.id, "block_id": lesson.block_id},
            )
        else:
            _add_history(
                db,
                user.id,
                "lesson_progress",
                title=f"Прогресс по {lesson.title}",
                detail=f"Статус: {p.status}, Прогресс: {p.progress_pct}%",
                payload={"lesson_id": lesson.id, "block_id": lesson.block_id},
            )
        db.commit()

    # авто-выдача достижений
    newly = apply_achievement_rules(db, user.id)
    unlocked_items = _fetch_unlocked_items(db, user.id, newly)

    return ActionResult(
        progress=LessonProgressOut(
            lesson_id=lesson.id,
            status=p.status,
            progress_pct=p.progress_pct,
            updated_at=p.updated_at,
            completed_at=p.completed_at,
        ),
        unlocked_achievements=unlocked_items,
    )


@router.post("/lessons/{lesson_id}/complete", response_model=ActionResult)
def complete_lesson(lesson_id: int, request: Request, db: Session = Depends(get_db)):
    # просто прокидываем в /progress с completed+100
    return update_progress(
        lesson_id=lesson_id,
        payload=UpdateLessonProgressIn(status="completed", progress_pct=100),
        request=request,
        db=db,
    )
