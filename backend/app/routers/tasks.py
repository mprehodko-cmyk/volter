from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import Lesson, Task, TaskAttempt, TaskHint, TaskOption, UserAchievement, UserLessonProgress, UserTopicSkill
from ..schemas_content import AchievementItem
from ..schemas_tasks import (
    PersonalizationOut,
    LearningPathOut,
    LearningPathStep,
    SubmitTaskIn,
    SubmitTaskResult,
    TaskAttemptOut,
    TaskDetail,
    TaskHintOut,
    TaskItem,
    TaskOptionOut,
    TopicSkillOut,
)
from ..services.achievement_rules import apply_achievement_rules
from ..services.task_engine import best_score_for_task, record_task_attempt

router = APIRouter()


def _task_stats(db: Session, user_id: int, task_id: int) -> tuple[int, int, bool]:
    attempts_count = (
        db.query(TaskAttempt).filter(TaskAttempt.user_id == user_id, TaskAttempt.task_id == task_id).count()
    )
    best_score = best_score_for_task(db, user_id, task_id)
    solved = (
        db.query(TaskAttempt)
        .filter(TaskAttempt.user_id == user_id, TaskAttempt.task_id == task_id, TaskAttempt.is_correct == True)
        .first()
        is not None
    )
    return attempts_count, best_score, solved


def _task_item(db: Session, user_id: int, task: Task) -> TaskItem:
    attempts_count, best_score, solved = _task_stats(db, user_id, task.id)
    return TaskItem(
        id=task.id,
        lesson_id=task.lesson_id,
        code=task.code,
        type=task.type,
        title=task.title,
        prompt=task.prompt,
        difficulty=task.difficulty,
        topic=task.topic,
        points=task.points,
        order_index=task.order_index,
        time_limit_sec=task.time_limit_sec,
        config=_public_config(task),
        attempts_count=attempts_count,
        best_score=best_score,
        solved=solved,
    )


def _public_config(task: Task) -> dict | None:
    if not task.config:
        return None
    hidden_keys = {"correct_answer", "correct_order", "required_components", "forbidden_components"}
    return {k: v for k, v in task.config.items() if k not in hidden_keys}


def _task_detail(db: Session, user_id: int, task: Task) -> TaskDetail:
    base = _task_item(db, user_id, task)
    options = (
        db.query(TaskOption)
        .filter(TaskOption.task_id == task.id)
        .order_by(TaskOption.order_index.asc())
        .all()
    )
    hints = (
        db.query(TaskHint)
        .filter(TaskHint.task_id == task.id)
        .order_by(TaskHint.order_index.asc())
        .all()
    )
    return TaskDetail(
        **base.model_dump(),
        options=[
            TaskOptionOut(id=o.id, label=o.label, text=o.text, order_index=o.order_index)
            for o in options
        ],
        hints=[
            TaskHintOut(id=h.id, text=h.text, penalty_points=h.penalty_points, order_index=h.order_index)
            for h in hints
        ],
    )


def _achievement_item(a, unlocked_at) -> AchievementItem:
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


def _next_task(db: Session, user_id: int, current: Task) -> Task | None:
    solved_subquery = (
        db.query(TaskAttempt.task_id)
        .filter(TaskAttempt.user_id == user_id, TaskAttempt.is_correct == True)
        .distinct()
        .subquery()
    )
    return (
        db.query(Task)
        .filter(
            Task.is_active == True,
            Task.id != current.id,
            Task.lesson_id == current.lesson_id,
        ~Task.id.in_(select(solved_subquery.c.task_id)),
        )
        .order_by(Task.order_index.asc())
        .first()
    )


@router.get("", response_model=list[TaskItem])
def list_tasks(
    request: Request,
    lesson_id: int | None = None,
    topic: str | None = None,
    difficulty: str | None = None,
    task_type: str | None = Query(default=None, alias="type"),
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    query = db.query(Task).filter(Task.is_active == True)
    if lesson_id is not None:
        query = query.filter(Task.lesson_id == lesson_id)
    if topic:
        query = query.filter(Task.topic == topic)
    if difficulty:
        query = query.filter(Task.difficulty == difficulty)
    if task_type:
        query = query.filter(Task.type == task_type)

    tasks = query.order_by(Task.lesson_id.asc(), Task.order_index.asc()).all()
    return [_task_item(db, user.id, task) for task in tasks]


@router.get("/recommended", response_model=PersonalizationOut)
def recommended_tasks(
    request: Request,
    limit: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    skills = db.query(UserTopicSkill).filter(UserTopicSkill.user_id == user.id).all()
    skill_map = {s.topic: s for s in skills}

    solved_subquery = (
        db.query(TaskAttempt.task_id)
        .filter(TaskAttempt.user_id == user.id, TaskAttempt.is_correct == True)
        .distinct()
        .subquery()
    )
    solved_select = select(solved_subquery.c.task_id)
    tasks_query = db.query(Task).filter(Task.is_active == True, ~Task.id.in_(solved_select))

    if skill_map:
        preferred = [s.recommended_difficulty for s in skill_map.values()]
        tasks_query = tasks_query.filter(Task.difficulty.in_(preferred))

    tasks = tasks_query.order_by(func.random()).limit(limit).all()
    if len(tasks) < limit:
        known_ids = [t.id for t in tasks] or [-1]
        tasks += (
            db.query(Task)
            .filter(Task.is_active == True, ~Task.id.in_(known_ids), ~Task.id.in_(solved_select))
            .order_by(Task.order_index.asc())
            .limit(limit - len(tasks))
            .all()
        )

    return PersonalizationOut(
        skills=[
            TopicSkillOut(
                topic=s.topic,
                attempts=s.attempts,
                correct=s.correct,
                mastery_pct=s.mastery_pct,
                recommended_difficulty=s.recommended_difficulty,
                updated_at=s.updated_at,
            )
            for s in skills
        ],
        recommended_tasks=[_task_item(db, user.id, task) for task in tasks],
    )


@router.get("/path", response_model=LearningPathOut)
def learning_path(
    request: Request,
    limit: int = Query(default=8, ge=1, le=30),
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    skills = db.query(UserTopicSkill).filter(UserTopicSkill.user_id == user.id).all()
    skill_map = {skill.topic: skill for skill in skills}
    progress_rows = db.query(UserLessonProgress).filter(UserLessonProgress.user_id == user.id).all()
    progress_map = {row.lesson_id: row for row in progress_rows}

    lessons = db.query(Lesson).order_by(Lesson.block_id.asc(), Lesson.order_index.asc()).all()
    candidates: list[tuple[int, Lesson, UserLessonProgress | None, UserTopicSkill | None, str]] = []
    for lesson in lessons:
        progress = progress_map.get(lesson.id)
        skill = skill_map.get(lesson.topic)
        status = progress.status if progress else "not_started"
        mastery = skill.mastery_pct if skill else 0
        if status == "completed" and mastery >= 80:
            continue
        if status == "in_progress":
            priority = 0
            reason = "Продолжи начатый урок"
        elif mastery < 50:
            priority = 1
            reason = "Тема проседает по результатам заданий"
        elif lesson.difficulty == (skill.recommended_difficulty if skill else "easy"):
            priority = 2
            reason = "Подходит по текущей сложности"
        else:
            priority = 3
            reason = "Следующий шаг учебной программы"
        candidates.append((priority, lesson, progress, skill, reason))

    candidates.sort(key=lambda item: (item[0], item[1].block_id, item[1].order_index))
    steps: list[LearningPathStep] = []
    focus_topic = None
    focus_reason = None

    solved_subquery = (
        db.query(TaskAttempt.task_id)
        .filter(TaskAttempt.user_id == user.id, TaskAttempt.is_correct == True)
        .distinct()
        .subquery()
    )
    solved_select = select(solved_subquery.c.task_id)

    for priority, lesson, progress, skill, reason in candidates[:limit]:
        next_task = (
            db.query(Task)
            .filter(Task.lesson_id == lesson.id, Task.is_active == True, ~Task.id.in_(solved_select))
            .order_by(Task.order_index.asc())
            .first()
        )
        if focus_topic is None:
            focus_topic = lesson.topic
            focus_reason = reason
        steps.append(
            LearningPathStep(
                lesson_id=lesson.id,
                lesson_title=lesson.title,
                block_id=lesson.block_id,
                topic=lesson.topic,
                difficulty=lesson.difficulty,
                status=progress.status if progress else "not_started",
                progress_pct=progress.progress_pct if progress else 0,
                mastery_pct=skill.mastery_pct if skill else 0,
                recommended_difficulty=skill.recommended_difficulty if skill else "easy",
                reason=reason,
                next_task=_task_item(db, user.id, next_task) if next_task else None,
            )
        )

    return LearningPathOut(
        current_focus_topic=focus_topic,
        current_focus_reason=focus_reason,
        steps=steps,
    )


@router.get("/{task_id}", response_model=TaskDetail)
def task_detail(task_id: int, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    task = db.query(Task).filter(Task.id == task_id, Task.is_active == True).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return _task_detail(db, user.id, task)


@router.post("/{task_id}/submit", response_model=SubmitTaskResult)
def submit_task(task_id: int, payload: SubmitTaskIn, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    task = db.query(Task).filter(Task.id == task_id, Task.is_active == True).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    attempt, _score_delta = record_task_attempt(
        db,
        user=user,
        task=task,
        answer=payload.answer,
        time_spent_sec=payload.time_spent_sec,
        hint_used=payload.hint_used,
    )
    db.commit()
    db.refresh(attempt)

    newly = apply_achievement_rules(db, user.id)
    unlocked = []
    for achievement in newly:
        row = (
            db.query(UserAchievement)
            .filter(UserAchievement.user_id == user.id, UserAchievement.achievement_id == achievement.id)
            .first()
        )
        unlocked.append(_achievement_item(achievement, row.unlocked_at if row else None))

    next_task = _next_task(db, user.id, task)
    hint = None
    if not attempt.is_correct:
        first_hint = (
            db.query(TaskHint)
            .filter(TaskHint.task_id == task.id)
            .order_by(TaskHint.order_index.asc())
            .first()
        )
        hint = first_hint.text if first_hint else None

    return SubmitTaskResult(
        attempt=TaskAttemptOut(
            id=attempt.id,
            task_id=attempt.task_id,
            is_correct=attempt.is_correct,
            score=attempt.score,
            submitted_answer=attempt.submitted_answer,
            time_spent_sec=attempt.time_spent_sec,
            hint_used=attempt.hint_used,
            created_at=attempt.created_at,
        ),
        correct=attempt.is_correct,
        score=attempt.score,
        max_score=task.points,
        explanation=task.explanation,
        hint=hint,
        unlocked_achievements=unlocked,
        next_task=_task_item(db, user.id, next_task) if next_task else None,
    )
