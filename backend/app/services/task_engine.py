from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import (
    Lesson,
    Task,
    TaskAttempt,
    TaskHint,
    TaskOption,
    User,
    UserHistoryEvent,
    UserLessonProgress,
    UserTopicSkill,
)
from .activity import add_daily_activity


DIFFICULTY_ORDER = ["easy", "medium", "hard"]


def normalize_answer(value: Any) -> Any:
    if isinstance(value, str):
        return " ".join(value.strip().lower().split())
    if isinstance(value, list):
        return [normalize_answer(x) for x in value]
    if isinstance(value, dict):
        return {str(k): normalize_answer(v) for k, v in sorted(value.items())}
    return value


def _option_keys(options: list[TaskOption]) -> set[str]:
    keys: set[str] = set()
    for option in options:
        keys.add(str(option.id))
        if option.label:
            keys.add(normalize_answer(option.label))
    return keys


def _option_ids(options: list[TaskOption]) -> set[str]:
    return {str(option.id) for option in options}


def _option_labels(options: list[TaskOption]) -> set[str]:
    return {str(normalize_answer(option.label)) for option in options if option.label}


def _answer_as_set(answer: Any) -> set[str]:
    if isinstance(answer, list):
        return {str(normalize_answer(x)) for x in answer}
    return {str(normalize_answer(answer))}


def evaluate_task(db: Session, task: Task, answer: Any) -> bool:
    options = (
        db.query(TaskOption)
        .filter(TaskOption.task_id == task.id)
        .order_by(TaskOption.order_index.asc())
        .all()
    )
    config = task.config or {}
    answer_norm = normalize_answer(answer)

    if task.type in {"single_choice", "quiz"}:
        correct = [o for o in options if o.is_correct]
        answer_set = _answer_as_set(answer_norm)
        return bool(correct) and len(answer_set) == 1 and bool(answer_set & _option_keys(correct))

    if task.type == "multiple_choice":
        correct = [o for o in options if o.is_correct]
        answer_set = _answer_as_set(answer_norm)
        return bool(correct) and (
            answer_set == _option_ids(correct) or answer_set == _option_labels(correct)
        )

    if task.type in {"ordering_algorithm", "code_puzzle"}:
        expected = config.get("correct_order", config.get("correct_answer"))
        return normalize_answer(expected) == answer_norm

    if task.type == "pc_assembly":
        required = set(normalize_answer(config.get("required_components", [])))
        forbidden = set(normalize_answer(config.get("forbidden_components", [])))
        selected = set(normalize_answer(answer if isinstance(answer, list) else [answer]))
        return required.issubset(selected) and selected.isdisjoint(forbidden)

    expected = config.get("correct_answer")
    return normalize_answer(expected) == answer_norm


def _next_difficulty(mastery_pct: int) -> str:
    if mastery_pct >= 80:
        return "hard"
    if mastery_pct >= 50:
        return "medium"
    return "easy"


def update_topic_skill(db: Session, user_id: int, task: Task, is_correct: bool) -> UserTopicSkill:
    skill = (
        db.query(UserTopicSkill)
        .filter(UserTopicSkill.user_id == user_id, UserTopicSkill.topic == task.topic)
        .first()
    )
    if not skill:
        skill = UserTopicSkill(
            user_id=user_id,
            topic=task.topic,
            attempts=0,
            correct=0,
            mastery_pct=0,
            recommended_difficulty="easy",
            updated_at=datetime.utcnow(),
        )
        db.add(skill)

    skill.attempts += 1
    if is_correct:
        skill.correct += 1
    skill.mastery_pct = int((skill.correct / skill.attempts) * 100) if skill.attempts else 0
    skill.recommended_difficulty = _next_difficulty(skill.mastery_pct)
    skill.updated_at = datetime.utcnow()
    return skill


def best_score_for_task(db: Session, user_id: int, task_id: int) -> int:
    value = (
        db.query(func.max(TaskAttempt.score))
        .filter(TaskAttempt.user_id == user_id, TaskAttempt.task_id == task_id)
        .scalar()
    )
    return int(value or 0)


def record_task_attempt(
    db: Session,
    *,
    user: User,
    task: Task,
    answer: Any,
    time_spent_sec: int | None,
    hint_used: bool,
) -> tuple[TaskAttempt, int]:
    is_correct = evaluate_task(db, task, answer)
    penalty = 0
    if hint_used:
        hint = (
            db.query(TaskHint)
            .filter(TaskHint.task_id == task.id)
            .order_by(TaskHint.order_index.asc())
            .first()
        )
        penalty = hint.penalty_points if hint else 0

    score = max(task.points - penalty, 0) if is_correct else 0
    previous_best = best_score_for_task(db, user.id, task.id)
    score_delta = max(score - previous_best, 0)

    attempt = TaskAttempt(
        user_id=user.id,
        task_id=task.id,
        submitted_answer=answer,
        is_correct=is_correct,
        score=score,
        time_spent_sec=time_spent_sec,
        hint_used=hint_used,
        created_at=datetime.utcnow(),
    )
    db.add(attempt)

    update_topic_skill(db, user.id, task, is_correct)

    if score_delta:
        user.total_points += score_delta

    add_daily_activity(
        db,
        user,
        points=score_delta,
        tasks_completed=1 if is_correct and previous_best == 0 else 0,
    )

    db.add(
        UserHistoryEvent(
            user_id=user.id,
            event_type="task_solved" if is_correct else "task_failed",
            title=("Решено задание: " if is_correct else "Ошибка в задании: ") + task.title,
            detail=task.explanation if is_correct else "Показана подсказка или объяснение.",
            payload={"task_id": task.id, "lesson_id": task.lesson_id, "score": score},
            created_at=datetime.utcnow(),
        )
    )

    _sync_lesson_progress_from_tasks(db, user, task.lesson_id)
    return attempt, score_delta


def _sync_lesson_progress_from_tasks(db: Session, user: User, lesson_id: int) -> None:
    task_ids = [
        x[0]
        for x in db.query(Task.id)
        .filter(Task.lesson_id == lesson_id, Task.is_active == True)
        .all()
    ]
    if not task_ids:
        return

    solved = (
        db.query(TaskAttempt.task_id)
        .filter(
            TaskAttempt.user_id == user.id,
            TaskAttempt.task_id.in_(task_ids),
            TaskAttempt.is_correct == True,
        )
        .distinct()
        .count()
    )
    progress_pct = int((solved / len(task_ids)) * 100)
    progress = (
        db.query(UserLessonProgress)
        .filter(UserLessonProgress.user_id == user.id, UserLessonProgress.lesson_id == lesson_id)
        .first()
    )
    if not progress:
        progress = UserLessonProgress(
            user_id=user.id,
            lesson_id=lesson_id,
            status="not_started",
            progress_pct=0,
            updated_at=datetime.utcnow(),
            completed_at=None,
        )
        db.add(progress)

    was_completed = progress.status == "completed"
    progress.progress_pct = max(progress.progress_pct or 0, progress_pct)
    if progress.progress_pct >= 100:
        progress.status = "completed"
        if progress.completed_at is None:
            progress.completed_at = datetime.utcnow()
        if not was_completed:
            lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
            add_daily_activity(db, user, lessons_completed=1)
            db.add(
                UserHistoryEvent(
                    user_id=user.id,
                    event_type="lesson_completed",
                    title=f"Завершён {lesson.title if lesson else 'урок'}",
                    detail=lesson.summary if lesson else "",
                    payload={"lesson_id": lesson_id},
                    created_at=datetime.utcnow(),
                )
            )
    elif progress.progress_pct > 0:
        progress.status = "in_progress"
    progress.updated_at = datetime.utcnow()
