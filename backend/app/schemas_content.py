from pydantic import BaseModel
from datetime import datetime
from typing import Optional, List


class BlockItem(BaseModel):
    id: int
    code: str
    title: str
    description: str
    order_index: int
    lessons_count: int


class LessonItem(BaseModel):
    id: int
    block_id: int
    title: str
    summary: str
    video_url: Optional[str] = None
    duration_sec: Optional[int] = None
    grade_from: Optional[int] = None
    grade_to: Optional[int] = None
    difficulty: str
    topic: str
    order_index: int


class LessonDetail(LessonItem):
    content: str
    tasks_count: int = 0


class BlockDetail(BaseModel):
    id: int
    code: str
    title: str
    description: str
    order_index: int
    lessons: List[LessonItem]


class AchievementItem(BaseModel):
    id: int
    code: str
    title: str
    description: str
    points: int
    badge_text: str
    order_index: int
    unlocked: bool
    unlocked_at: Optional[datetime] = None


class AchievementsResponse(BaseModel):
    total: int
    unlocked: int
    progress_pct: int
    last_unlocked: Optional[AchievementItem] = None
    items: List[AchievementItem]


class HistoryItem(BaseModel):
    id: int
    event_type: str
    title: str
    detail: str
    created_at: datetime


class HistoryResponse(BaseModel):
    items: List[HistoryItem]


class LearningRecentItem(BaseModel):
    title: str
    lesson_topic: str
    brief: str


class LearningSummary(BaseModel):
    recent: List[LearningRecentItem]
    purpose: List[str]
