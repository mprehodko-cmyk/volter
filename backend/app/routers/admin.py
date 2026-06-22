from __future__ import annotations

from io import BytesIO

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..config import settings
from ..db import get_db
from ..models import (
    Achievement,
    Block,
    Lesson,
    Task,
    TaskHint,
    TaskOption,
    User,
    VideoAsset,
)
from ..schemas_admin import (
    AchievementIn,
    AchievementPatch,
    BlockIn,
    BlockPatch,
    LessonIn,
    LessonPatch,
    TaskIn,
    TaskPatch,
    VideoAssetOut,
)
from ..schemas_content import AchievementItem, BlockItem, LessonDetail, LessonItem
from ..schemas_tasks import TaskDetail, TaskHintOut, TaskOptionOut
from ..services.storage import upload_video_object

router = APIRouter()
_UPLOAD_CHUNK_SIZE = 1024 * 1024


def _require_admin(request: Request, db: Session) -> User:
    user = get_current_user(request, db)
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Conflict with existing data") from exc


def _patch_model(obj, payload) -> None:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(obj, field, value)


def _lesson_out(db: Session, lesson: Lesson) -> LessonDetail:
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
        tasks_count=db.query(Task).filter(Task.lesson_id == lesson.id).count(),
    )


def _task_out(db: Session, task: Task) -> TaskDetail:
    options = (
        db.query(TaskOption)
        .filter(TaskOption.task_id == task.id)
        .order_by(TaskOption.order_index.asc())
        .all()
    )
    hints = db.query(TaskHint).filter(TaskHint.task_id == task.id).order_by(TaskHint.order_index.asc()).all()
    return TaskDetail(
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
        config=task.config,
        attempts_count=0,
        best_score=0,
        solved=False,
        options=[TaskOptionOut(id=o.id, label=o.label, text=o.text, order_index=o.order_index) for o in options],
        hints=[TaskHintOut(id=h.id, text=h.text, penalty_points=h.penalty_points, order_index=h.order_index) for h in hints],
    )


def _replace_task_children(db: Session, task: Task, payload: TaskIn | TaskPatch) -> None:
    data = payload.model_dump(exclude_unset=True)
    if "options" in data and data["options"] is not None:
        db.query(TaskOption).filter(TaskOption.task_id == task.id).delete()
        for option in data["options"]:
            db.add(TaskOption(task_id=task.id, **option))
    if "hints" in data and data["hints"] is not None:
        db.query(TaskHint).filter(TaskHint.task_id == task.id).delete()
        for hint in data["hints"]:
            db.add(TaskHint(task_id=task.id, **hint))


def _achievement_out(achievement: Achievement) -> AchievementItem:
    return AchievementItem(
        id=achievement.id,
        code=achievement.code,
        title=achievement.title,
        description=achievement.description,
        points=achievement.points,
        badge_text=achievement.badge_text,
        order_index=achievement.order_index,
        unlocked=False,
        unlocked_at=None,
    )


def _video_out(video: VideoAsset) -> VideoAssetOut:
    return VideoAssetOut(
        id=video.id,
        lesson_id=video.lesson_id,
        original_filename=video.original_filename,
        stored_filename=video.stored_filename,
        bucket=video.bucket,
        object_key=video.object_key,
        url=video.url,
        content_type=video.content_type,
        size_bytes=video.size_bytes,
        etag=video.etag,
        status=video.status,
        metadata_json=video.metadata_json,
        uploaded_by=video.uploaded_by,
        created_at=video.created_at,
    )


async def _read_limited_upload(file: UploadFile) -> bytes:
    data = bytearray()
    while True:
        chunk = await file.read(_UPLOAD_CHUNK_SIZE)
        if not chunk:
            break
        data.extend(chunk)
        if len(data) > settings.max_video_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Video exceeds max size of {settings.max_video_upload_bytes} bytes",
            )
    return bytes(data)


@router.get("/blocks", response_model=list[BlockItem])
def admin_blocks(request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    blocks = db.query(Block).order_by(Block.order_index.asc()).all()
    return [
        BlockItem(
            id=b.id,
            code=b.code,
            title=b.title,
            description=b.description,
            order_index=b.order_index,
            lessons_count=db.query(Lesson).filter(Lesson.block_id == b.id).count(),
        )
        for b in blocks
    ]


@router.post("/blocks", response_model=BlockItem)
def create_block(payload: BlockIn, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    block = Block(**payload.model_dump())
    db.add(block)
    _commit_or_conflict(db)
    db.refresh(block)
    return BlockItem(**payload.model_dump(), id=block.id, lessons_count=0)


@router.patch("/blocks/{block_id}", response_model=BlockItem)
def update_block(block_id: int, payload: BlockPatch, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    block = db.query(Block).filter(Block.id == block_id).first()
    if not block:
        raise HTTPException(status_code=404, detail="Block not found")
    _patch_model(block, payload)
    _commit_or_conflict(db)
    db.refresh(block)
    return BlockItem(
        id=block.id,
        code=block.code,
        title=block.title,
        description=block.description,
        order_index=block.order_index,
        lessons_count=db.query(Lesson).filter(Lesson.block_id == block.id).count(),
    )


@router.delete("/blocks/{block_id}")
def delete_block(block_id: int, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    block = db.query(Block).filter(Block.id == block_id).first()
    if not block:
        raise HTTPException(status_code=404, detail="Block not found")
    if db.query(Lesson).filter(Lesson.block_id == block.id).first():
        raise HTTPException(status_code=409, detail="Block has lessons")
    db.delete(block)
    _commit_or_conflict(db)
    return {"ok": True}


@router.get("/lessons", response_model=list[LessonItem])
def admin_lessons(request: Request, block_id: int | None = None, db: Session = Depends(get_db)):
    _require_admin(request, db)
    query = db.query(Lesson)
    if block_id is not None:
        query = query.filter(Lesson.block_id == block_id)
    lessons = query.order_by(Lesson.block_id.asc(), Lesson.order_index.asc()).all()
    return [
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
        )
        for l in lessons
    ]


@router.post("/lessons", response_model=LessonDetail)
def create_lesson(payload: LessonIn, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    if not db.query(Block).filter(Block.id == payload.block_id).first():
        raise HTTPException(status_code=404, detail="Block not found")
    lesson = Lesson(**payload.model_dump())
    db.add(lesson)
    _commit_or_conflict(db)
    db.refresh(lesson)
    return _lesson_out(db, lesson)


@router.patch("/lessons/{lesson_id}", response_model=LessonDetail)
def update_lesson(lesson_id: int, payload: LessonPatch, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    _patch_model(lesson, payload)
    _commit_or_conflict(db)
    db.refresh(lesson)
    return _lesson_out(db, lesson)


@router.delete("/lessons/{lesson_id}")
def delete_lesson(lesson_id: int, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found")
    if db.query(Task).filter(Task.lesson_id == lesson.id).first():
        raise HTTPException(status_code=409, detail="Lesson has tasks")
    db.delete(lesson)
    _commit_or_conflict(db)
    return {"ok": True}


@router.get("/tasks", response_model=list[TaskDetail])
def admin_tasks(request: Request, lesson_id: int | None = None, db: Session = Depends(get_db)):
    _require_admin(request, db)
    query = db.query(Task)
    if lesson_id is not None:
        query = query.filter(Task.lesson_id == lesson_id)
    return [_task_out(db, task) for task in query.order_by(Task.lesson_id.asc(), Task.order_index.asc()).all()]


@router.post("/tasks", response_model=TaskDetail)
def create_task(payload: TaskIn, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    data = payload.model_dump(exclude={"options", "hints"})
    task = Task(**data)
    db.add(task)
    db.flush()
    _replace_task_children(db, task, payload)
    _commit_or_conflict(db)
    db.refresh(task)
    return _task_out(db, task)


@router.patch("/tasks/{task_id}", response_model=TaskDetail)
def update_task(task_id: int, payload: TaskPatch, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    for field, value in payload.model_dump(exclude_unset=True, exclude={"options", "hints"}).items():
        setattr(task, field, value)
    _replace_task_children(db, task, payload)
    _commit_or_conflict(db)
    db.refresh(task)
    return _task_out(db, task)


@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.query(TaskOption).filter(TaskOption.task_id == task.id).delete()
    db.query(TaskHint).filter(TaskHint.task_id == task.id).delete()
    db.delete(task)
    _commit_or_conflict(db)
    return {"ok": True}


@router.get("/achievements", response_model=list[AchievementItem])
def admin_achievements(request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    return [_achievement_out(a) for a in db.query(Achievement).order_by(Achievement.order_index.asc()).all()]


@router.post("/achievements", response_model=AchievementItem)
def create_achievement(payload: AchievementIn, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    achievement = Achievement(**payload.model_dump())
    db.add(achievement)
    _commit_or_conflict(db)
    db.refresh(achievement)
    return _achievement_out(achievement)


@router.patch("/achievements/{achievement_id}", response_model=AchievementItem)
def update_achievement(
    achievement_id: int,
    payload: AchievementPatch,
    request: Request,
    db: Session = Depends(get_db),
):
    _require_admin(request, db)
    achievement = db.query(Achievement).filter(Achievement.id == achievement_id).first()
    if not achievement:
        raise HTTPException(status_code=404, detail="Achievement not found")
    _patch_model(achievement, payload)
    _commit_or_conflict(db)
    db.refresh(achievement)
    return _achievement_out(achievement)


@router.delete("/achievements/{achievement_id}")
def delete_achievement(achievement_id: int, request: Request, db: Session = Depends(get_db)):
    _require_admin(request, db)
    achievement = db.query(Achievement).filter(Achievement.id == achievement_id).first()
    if not achievement:
        raise HTTPException(status_code=404, detail="Achievement not found")
    db.delete(achievement)
    _commit_or_conflict(db)
    return {"ok": True}


@router.post("/videos", response_model=VideoAssetOut)
async def upload_video(
    request: Request,
    lesson_id: int | None = Form(default=None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    user = _require_admin(request, db)
    content_type = file.content_type or "application/octet-stream"
    if content_type not in settings.allowed_video_content_types:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported video content type. Allowed: {', '.join(settings.allowed_video_content_types)}",
        )

    raw = await _read_limited_upload(file)
    if not raw:
        raise HTTPException(status_code=422, detail="Empty upload")

    lesson = None
    if lesson_id is not None:
        lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
        if not lesson:
            raise HTTPException(status_code=404, detail="Lesson not found")

    stored = upload_video_object(
        fileobj=BytesIO(raw),
        original_filename=file.filename or "video",
        content_type=content_type,
        size_bytes=len(raw),
    )
    video = VideoAsset(
        lesson_id=lesson_id,
        original_filename=file.filename or "video",
        stored_filename=stored.stored_filename,
        bucket=stored.bucket,
        object_key=stored.object_key,
        url=stored.url,
        content_type=content_type,
        size_bytes=len(raw),
        etag=stored.etag,
        status="ready",
        metadata_json={"storage": "s3", "provider": "minio", "validated_content_type": content_type},
        uploaded_by=user.id,
    )
    db.add(video)
    if lesson:
        lesson.video_url = stored.url
    _commit_or_conflict(db)
    db.refresh(video)
    return _video_out(video)


@router.get("/videos", response_model=list[VideoAssetOut])
def list_videos(request: Request, lesson_id: int | None = None, db: Session = Depends(get_db)):
    _require_admin(request, db)
    query = db.query(VideoAsset)
    if lesson_id is not None:
        query = query.filter(VideoAsset.lesson_id == lesson_id)
    return [_video_out(video) for video in query.order_by(VideoAsset.created_at.desc()).all()]
