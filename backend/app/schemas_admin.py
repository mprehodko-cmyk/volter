from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class BlockIn(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    order_index: int = 0


class BlockPatch(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    order_index: int | None = None


class LessonIn(BaseModel):
    block_id: int
    title: str = Field(min_length=1, max_length=200)
    summary: str = ""
    content: str = ""
    video_url: str | None = None
    duration_sec: int | None = Field(default=None, ge=0)
    grade_from: int | None = Field(default=None, ge=1, le=11)
    grade_to: int | None = Field(default=None, ge=1, le=11)
    difficulty: str = "medium"
    topic: str = "general"
    order_index: int = 0


class LessonPatch(BaseModel):
    block_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    summary: str | None = None
    content: str | None = None
    video_url: str | None = None
    duration_sec: int | None = Field(default=None, ge=0)
    grade_from: int | None = Field(default=None, ge=1, le=11)
    grade_to: int | None = Field(default=None, ge=1, le=11)
    difficulty: str | None = None
    topic: str | None = None
    order_index: int | None = None


class TaskOptionIn(BaseModel):
    label: str = ""
    text: str
    is_correct: bool = False
    order_index: int = 0


class TaskHintIn(BaseModel):
    text: str
    penalty_points: int = Field(default=0, ge=0)
    order_index: int = 0


class TaskIn(BaseModel):
    lesson_id: int
    code: str = Field(min_length=1, max_length=64)
    type: str
    title: str = Field(min_length=1, max_length=200)
    prompt: str = ""
    explanation: str = ""
    difficulty: str = "medium"
    topic: str = "general"
    points: int = Field(default=10, ge=0)
    order_index: int = 0
    time_limit_sec: int | None = Field(default=None, ge=0)
    config: dict[str, Any] | None = None
    is_active: bool = True
    options: list[TaskOptionIn] = []
    hints: list[TaskHintIn] = []


class TaskPatch(BaseModel):
    lesson_id: int | None = None
    code: str | None = Field(default=None, min_length=1, max_length=64)
    type: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    prompt: str | None = None
    explanation: str | None = None
    difficulty: str | None = None
    topic: str | None = None
    points: int | None = Field(default=None, ge=0)
    order_index: int | None = None
    time_limit_sec: int | None = Field(default=None, ge=0)
    config: dict[str, Any] | None = None
    is_active: bool | None = None
    options: list[TaskOptionIn] | None = None
    hints: list[TaskHintIn] | None = None


class AchievementIn(BaseModel):
    code: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    points: int = Field(default=0, ge=0)
    badge_text: str = "D"
    category: str = "progress"
    trigger_metric: str | None = None
    trigger_threshold: int | None = Field(default=None, ge=0)
    order_index: int = 0


class AchievementPatch(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=32)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    points: int | None = Field(default=None, ge=0)
    badge_text: str | None = None
    category: str | None = None
    trigger_metric: str | None = None
    trigger_threshold: int | None = Field(default=None, ge=0)
    order_index: int | None = None


class VideoAssetOut(BaseModel):
    id: int
    lesson_id: int | None
    original_filename: str
    stored_filename: str
    bucket: str
    object_key: str
    url: str
    content_type: str
    size_bytes: int
    etag: str | None
    status: str
    metadata_json: dict[str, Any] | None
    uploaded_by: int
    created_at: datetime
