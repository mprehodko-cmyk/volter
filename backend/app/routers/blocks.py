from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..db import get_db
from ..models import Block, Lesson, Task
from ..schemas_content import BlockItem, BlockDetail, LessonDetail, LessonItem

router = APIRouter()


@router.get("", response_model=list[BlockItem])
def list_blocks(db: Session = Depends(get_db)):
    rows = (
        db.query(
            Block,
            func.count(Lesson.id).label("lessons_count")
        )
        .outerjoin(Lesson, Lesson.block_id == Block.id)
        .group_by(Block.id)
        .order_by(Block.order_index.asc())
        .all()
    )

    return [
        BlockItem(
            id=b.id,
            code=b.code,
            title=b.title,
            description=b.description,
            order_index=b.order_index,
            lessons_count=int(cnt),
        )
        for b, cnt in rows
    ]


@router.get("/{block_id}", response_model=BlockDetail)
def block_detail(block_id: int, db: Session = Depends(get_db)):
    b = db.query(Block).filter(Block.id == block_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Block not found")

    lessons = (
        db.query(Lesson)
        .filter(Lesson.block_id == b.id)
        .order_by(Lesson.order_index.asc())
        .all()
    )

    return BlockDetail(
        id=b.id,
        code=b.code,
        title=b.title,
        description=b.description,
        order_index=b.order_index,
        lessons=[
            LessonItem(
                id=l.id,
                block_id=l.block_id,
                title=l.title,
                summary=l.summary,
                video_url=l.video_url,
                duration_sec=l.duration_sec,
                grade_from=l.grade_from,
                grade_to=l.grade_to,
                difficulty=l.difficulty,
                topic=l.topic,
                order_index=l.order_index,
            ) for l in lessons
        ]
    )


@router.get("/lessons/{lesson_id}", response_model=LessonDetail)
def lesson_detail(lesson_id: int, db: Session = Depends(get_db)):
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")

    tasks_count = db.query(Task).filter(Task.lesson_id == lesson.id, Task.is_active == True).count()

    return LessonDetail(
        id=lesson.id,
        block_id=lesson.block_id,
        title=lesson.title,
        summary=lesson.summary,
        content=lesson.content,
        video_url=lesson.video_url,
        duration_sec=lesson.duration_sec,
        grade_from=lesson.grade_from,
        grade_to=lesson.grade_to,
        difficulty=lesson.difficulty,
        topic=lesson.topic,
        order_index=lesson.order_index,
        tasks_count=tasks_count,
    )
