from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..db import get_db
from ..models import Block, Lesson
from ..schemas_content import BlockItem, BlockDetail, LessonItem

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
                order_index=l.order_index
            ) for l in lessons
        ]
    )
