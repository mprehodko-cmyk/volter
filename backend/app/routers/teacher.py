from __future__ import annotations

import csv
from io import StringIO

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import User, UserDailyActivity
from ..schemas_teacher import (
    ClassAnalyticsResponse,
    ClassTimelineAnalyticsResponse,
    ClassTopicAnalyticsResponse,
    DailyAnalyticsItem,
    StudentAnalyticsItem,
    TopicAnalyticsItem,
)
from ..services.stats import UserStats, aggregate_topic_stats, aggregate_user_stats

router = APIRouter()


def _require_teacher(user: User) -> None:
    if user.role not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Teacher role required")


def _class_students(db: Session, class_name: str) -> list[User]:
    return (
        db.query(User)
        .filter(User.class_name == class_name, User.role == "student")
        .order_by(User.total_points.desc(), User.id.asc())
        .all()
    )


def _student_item(user: User, stats: UserStats) -> StudentAnalyticsItem:
    return StudentAnalyticsItem(
        user_id=user.id,
        fullname=user.fullname,
        class_name=user.class_name,
        total_points=user.total_points,
        completed_lessons=stats.completed_lessons,
        solved_tasks=stats.solved_tasks,
        attempts=stats.attempts,
        accuracy_pct=stats.accuracy_pct,
        achievements_count=stats.achievements_count,
        current_streak=user.current_streak,
    )


@router.get("/classes/{class_name}/analytics", response_model=ClassAnalyticsResponse)
def class_analytics(class_name: str, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    _require_teacher(user)
    students = _class_students(db, class_name)
    stats_by_user = aggregate_user_stats(db, [student.id for student in students])
    items = [_student_item(student, stats_by_user[student.id]) for student in students]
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
    student_ids = [student.id for student in _class_students(db, class_name)]
    topics = [
        TopicAnalyticsItem(
            topic=row.topic,
            attempts=row.attempts,
            correct=row.correct,
            accuracy_pct=row.accuracy_pct,
            solved_tasks=row.solved_tasks,
        )
        for row in aggregate_topic_stats(db, student_ids)
    ]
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
    student_ids = [student.id for student in _class_students(db, class_name)]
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
    students = _class_students(db, class_name)
    stats_by_user = aggregate_user_stats(db, [student.id for student in students])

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
        item = _student_item(student, stats_by_user[student.id])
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
