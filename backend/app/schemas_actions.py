from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List

from .schemas_content import AchievementItem


class UpdateLessonProgressIn(BaseModel):
    status: Optional[str] = Field(default=None, description="not_started|in_progress|completed")
    progress_pct: Optional[int] = Field(default=None, ge=0, le=100)


class LessonProgressOut(BaseModel):
    lesson_id: int
    status: str
    progress_pct: int
    updated_at: datetime
    completed_at: Optional[datetime] = None


class ActionResult(BaseModel):
    progress: LessonProgressOut
    unlocked_achievements: List[AchievementItem] = []


class LessonWithProgress(BaseModel):
    id: int
    title: str
    summary: str
    video_url: Optional[str] = None
    duration_sec: Optional[int] = None
    difficulty: str
    topic: str
    order_index: int

    status: str
    progress_pct: int
    completed_at: Optional[datetime] = None


class BlockWithProgress(BaseModel):
    block_id: int
    code: str
    title: str
    description: str
    order_index: int

    total_lessons: int
    completed_lessons: int
    progress_pct: int

    lessons: List[LessonWithProgress]
