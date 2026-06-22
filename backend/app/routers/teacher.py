from __future__ import annotations

import csv
from io import StringIO

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import Task, TaskAttempt, User, UserAchievement, UserDailyActivity, UserLessonProgress
from ..schemas_teacher import (
    ClassAnalyticsResponse,
    ClassTimelineAnalyticsResponse,
    ClassTopicAnalyticsResponse,
    DailyAnalyticsItem,
    StudentAnalyticsItem,
    TopicAnalyticsItem,
)

router = APIRouter()


def _require_teacher(user: User) -> None:
    if user.role not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Teacher role required")


def _student_item(db: Session, user: User) -> StudentAnalyticsItem:
    attempts = db.query(TaskAttempt).filter(TaskAttempt.user_id == user.id).count()
    correct = (
        db.query(TaskAttempt)
        .filter(TaskAttempt.user_id == user.id, TaskAttempt.is_correct == True)
        .count()
    )
    return StudentAnalyticsItem(
        user_id=user.id,
        fullname=user.fullname,
        class_name=user.class_name,
        total_points=user.total_points,
        completed_lessons=(
            db.query(UserLessonProgress)
            .filter(UserLessonProgress.user_id == user.id, UserLessonProgress.status == "completed")
            .count()
        ),
        solved_tasks=(
            db.query(TaskAttempt.task_id)
            .filter(TaskAttempt.user_id == user.id, TaskAttempt.is_correct == True)
            .distinct()
            .count()
        ),
        attempts=attempts,
        accuracy_pct=int((correct / attempts) * 100) if attempts else 0,
        achievements_count=db.query(UserAchievement).filter(UserAchievement.user_id == user.id).count(),
        current_streak=user.current_streak,
    )


@router.get("/classes/{class_name}/analytics", response_model=ClassAnalyticsResponse)
def class_analytics(class_name: str, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    _require_teacher(user)
    students = (
        db.query(User)
        .filter(User.class_name == class_name, User.role == "student")
        .order_by(User.total_points.desc(), User.id.asc())
        .all()
    )
    items = [_student_item(db, student) for student in students]
    avg_points = int(sum(x.total_points for x in items) / len(items)) if items else 0
    avg_accuracy = int(sum(x.accuracy_pct for x in items) / len(items)) if items else 0
    return ClassAnalyticsResponse(
        class_name=class_name,
        students_count=len(items),
        avg_points=avg_points,
        avg_accuracy_pct=avg_accuracy,
        students=items,
    )


@router.get("/classes/{class_name}/analytics/topics", response_model=ClassTopicAnalyticsResponse)
def class_topic_analytics(class_name: str, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    _require_teacher(user)
    student_ids = [row.id for row in db.query(User.id).filter(User.class_name == class_name, User.role == "student")]
    if not student_ids:
        return ClassTopicAnalyticsResponse(class_name=class_name, topics=[])

    rows = (
        db.query(
            Task.topic.label("topic"),
            func.count(TaskAttempt.id).label("attempts"),
            func.sum(case((TaskAttempt.is_correct == True, 1), else_=0)).label("correct"),
        )
        .join(Task, Task.id == TaskAttempt.task_id)
        .filter(TaskAttempt.user_id.in_(student_ids))
        .group_by(Task.topic)
        .all()
    )
    topics: list[TopicAnalyticsItem] = []
    for row in rows:
        correct = int(row.correct or 0)
        attempts = int(row.attempts or 0)
        solved = (
            db.query(TaskAttempt.task_id)
            .join(Task, Task.id == TaskAttempt.task_id)
            .filter(
                TaskAttempt.user_id.in_(student_ids),
                TaskAttempt.is_correct == True,
                Task.topic == row.topic,
            )
            .distinct()
            .count()
        )
        topics.append(
            TopicAnalyticsItem(
                topic=row.topic,
                attempts=attempts,
                correct=correct,
                accuracy_pct=int((correct / attempts) * 100) if attempts else 0,
                solved_tasks=solved,
            )
        )
    topics.sort(key=lambda item: item.accuracy_pct)
    return ClassTopicAnalyticsResponse(class_name=class_name, topics=topics)


@router.get("/classes/{class_name}/analytics/timeline", response_model=ClassTimelineAnalyticsResponse)
def class_timeline_analytics(
    class_name: str,
    request: Request,
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    _require_teacher(user)
    student_ids = [row.id for row in db.query(User.id).filter(User.class_name == class_name, User.role == "student")]
    if not student_ids:
        return ClassTimelineAnalyticsResponse(class_name=class_name, days=[])

    rows = (
        db.query(
            UserDailyActivity.activity_date.label("date"),
            func.count(func.distinct(UserDailyActivity.user_id)).label("active_students"),
            func.sum(UserDailyActivity.points_earned).label("points_earned"),
            func.sum(UserDailyActivity.tasks_completed).label("tasks_completed"),
            func.sum(UserDailyActivity.lessons_completed).label("lessons_completed"),
        )
        .filter(UserDailyActivity.user_id.in_(student_ids))
        .group_by(UserDailyActivity.activity_date)
        .order_by(UserDailyActivity.activity_date.desc())
        .limit(days)
        .all()
    )
    items = [
        DailyAnalyticsItem(
            date=row.date.isoformat(),
            active_students=int(row.active_students or 0),
            points_earned=int(row.points_earned or 0),
            tasks_completed=int(row.tasks_completed or 0),
            lessons_completed=int(row.lessons_completed or 0),
        )
        for row in rows
    ]
    items.reverse()
    return ClassTimelineAnalyticsResponse(class_name=class_name, days=items)


@router.get("/classes/{class_name}/analytics/export.csv")
def export_class_analytics_csv(class_name: str, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    _require_teacher(user)
    students = (
        db.query(User)
        .filter(User.class_name == class_name, User.role == "student")
        .order_by(User.total_points.desc(), User.id.asc())
        .all()
    )
    out = StringIO()
    writer = csv.writer(out)
    writer.writerow(
        [
            "user_id",
            "fullname",
            "class",
            "total_points",
            "completed_lessons",
            "solved_tasks",
            "attempts",
            "accuracy_pct",
            "achievements_count",
            "current_streak",
        ]
    )
    for student in students:
        item = _student_item(db, student)
        writer.writerow(
            [
                item.user_id,
                item.fullname,
                item.class_name,
                item.total_points,
                item.completed_lessons,
                item.solved_tasks,
                item.attempts,
                item.accuracy_pct,
                item.achievements_count,
                item.current_streak,
            ]
        )
    return Response(
        content=out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="class-{class_name}-analytics.csv"'},
    )
