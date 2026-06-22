from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..db import get_db
from ..models import (
    DiscussionMessage,
    DiscussionThread,
    GroupAssignment,
    GroupSubmission,
    Lesson,
    User,
)
from ..schemas_social import (
    AssignmentOut,
    CreateAssignmentIn,
    CreateThreadIn,
    DiscussionMessageOut,
    DiscussionThreadDetail,
    DiscussionThreadOut,
    MessageIn,
    SubmissionOut,
    SubmitAssignmentIn,
)

router = APIRouter()


def _require_teacher(user: User) -> None:
    if user.role not in {"teacher", "admin"}:
        raise HTTPException(status_code=403, detail="Teacher role required")


def _thread_out(db: Session, thread: DiscussionThread) -> DiscussionThreadOut:
    author = db.query(User).filter(User.id == thread.author_id).first()
    count = db.query(DiscussionMessage).filter(DiscussionMessage.thread_id == thread.id).count()
    return DiscussionThreadOut(
        id=thread.id,
        lesson_id=thread.lesson_id,
        author_id=thread.author_id,
        author_name=author.fullname if author else "Unknown",
        title=thread.title,
        messages_count=count,
        created_at=thread.created_at,
    )


def _message_out(db: Session, message: DiscussionMessage) -> DiscussionMessageOut:
    author = db.query(User).filter(User.id == message.author_id).first()
    return DiscussionMessageOut(
        id=message.id,
        thread_id=message.thread_id,
        author_id=message.author_id,
        author_name=author.fullname if author else "Unknown",
        body=message.body,
        created_at=message.created_at,
    )


@router.get("/discussions", response_model=list[DiscussionThreadOut])
def list_threads(
    request: Request,
    lesson_id: int | None = None,
    db: Session = Depends(get_db),
):
    get_current_user(request, db)
    query = db.query(DiscussionThread)
    if lesson_id is not None:
        query = query.filter(DiscussionThread.lesson_id == lesson_id)
    threads = query.order_by(DiscussionThread.created_at.desc()).limit(50).all()
    return [_thread_out(db, thread) for thread in threads]


@router.post("/discussions", response_model=DiscussionThreadDetail)
def create_thread(payload: CreateThreadIn, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if payload.lesson_id is not None:
        lesson = db.query(Lesson).filter(Lesson.id == payload.lesson_id).first()
        if not lesson:
            raise HTTPException(status_code=404, detail="Lesson not found")

    thread = DiscussionThread(
        lesson_id=payload.lesson_id,
        author_id=user.id,
        title=payload.title.strip(),
        created_at=datetime.utcnow(),
    )
    db.add(thread)
    db.commit()
    db.refresh(thread)

    message = DiscussionMessage(
        thread_id=thread.id,
        author_id=user.id,
        body=payload.body.strip(),
        created_at=datetime.utcnow(),
    )
    db.add(message)
    db.commit()
    db.refresh(message)

    base = _thread_out(db, thread)
    return DiscussionThreadDetail(**base.model_dump(), messages=[_message_out(db, message)])


@router.get("/discussions/{thread_id}", response_model=DiscussionThreadDetail)
def thread_detail(thread_id: int, request: Request, db: Session = Depends(get_db)):
    get_current_user(request, db)
    thread = db.query(DiscussionThread).filter(DiscussionThread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    messages = (
        db.query(DiscussionMessage)
        .filter(DiscussionMessage.thread_id == thread.id)
        .order_by(DiscussionMessage.created_at.asc())
        .all()
    )
    base = _thread_out(db, thread)
    return DiscussionThreadDetail(
        **base.model_dump(),
        messages=[_message_out(db, message) for message in messages],
    )


@router.post("/discussions/{thread_id}/messages", response_model=DiscussionMessageOut)
def add_message(thread_id: int, payload: MessageIn, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    thread = db.query(DiscussionThread).filter(DiscussionThread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")
    message = DiscussionMessage(
        thread_id=thread.id,
        author_id=user.id,
        body=payload.body.strip(),
        created_at=datetime.utcnow(),
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return _message_out(db, message)


@router.get("/assignments", response_model=list[AssignmentOut])
def list_assignments(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    query = db.query(GroupAssignment)
    if user.role not in {"teacher", "admin"}:
        query = query.filter(GroupAssignment.class_name == user.class_name)
    rows = query.order_by(GroupAssignment.created_at.desc()).limit(50).all()
    return [
        AssignmentOut(
            id=row.id,
            class_name=row.class_name,
            title=row.title,
            description=row.description,
            created_by=row.created_by,
            due_at=row.due_at,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.post("/assignments", response_model=AssignmentOut)
def create_assignment(payload: CreateAssignmentIn, request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    _require_teacher(user)
    assignment = GroupAssignment(
        class_name=payload.class_name.strip(),
        title=payload.title.strip(),
        description=payload.description.strip(),
        created_by=user.id,
        due_at=payload.due_at,
        created_at=datetime.utcnow(),
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return AssignmentOut(
        id=assignment.id,
        class_name=assignment.class_name,
        title=assignment.title,
        description=assignment.description,
        created_by=assignment.created_by,
        due_at=assignment.due_at,
        created_at=assignment.created_at,
    )


@router.post("/assignments/{assignment_id}/submit", response_model=SubmissionOut)
def submit_assignment(
    assignment_id: int,
    payload: SubmitAssignmentIn,
    request: Request,
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    assignment = db.query(GroupAssignment).filter(GroupAssignment.id == assignment_id).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found")
    if user.role == "student" and assignment.class_name != user.class_name:
        raise HTTPException(status_code=403, detail="Assignment is for another class")

    submission = (
        db.query(GroupSubmission)
        .filter(GroupSubmission.assignment_id == assignment.id, GroupSubmission.user_id == user.id)
        .first()
    )
    if not submission:
        submission = GroupSubmission(assignment_id=assignment.id, user_id=user.id)
        db.add(submission)
    submission.body = payload.body.strip()
    submission.status = "submitted"
    submission.submitted_at = datetime.utcnow()
    db.commit()
    db.refresh(submission)
    return SubmissionOut(
        id=submission.id,
        assignment_id=submission.assignment_id,
        user_id=submission.user_id,
        body=submission.body,
        status=submission.status,
        submitted_at=submission.submitted_at,
    )

