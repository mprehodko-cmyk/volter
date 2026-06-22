from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class TaskOptionOut(BaseModel):
    id: int
    label: str
    text: str
    order_index: int


class TaskHintOut(BaseModel):
    id: int
    text: str
    penalty_points: int
    order_index: int


class TaskItem(BaseModel):
    id: int
    lesson_id: int
    code: str
    type: str
    title: str
    prompt: str
    difficulty: str
    topic: str
    points: int
    order_index: int
    time_limit_sec: Optional[int] = None
    config: dict[str, Any] | None = None
    attempts_count: int = 0
    best_score: int = 0
    solved: bool = False


class TaskDetail(TaskItem):
    options: list[TaskOptionOut] = []
    hints: list[TaskHintOut] = []


class SubmitTaskIn(BaseModel):
    answer: Any
    time_spent_sec: Optional[int] = Field(default=None, ge=0)
    hint_used: bool = False


class TaskAttemptOut(BaseModel):
    id: int
    task_id: int
    is_correct: bool
    score: int
    submitted_answer: Any = None
    time_spent_sec: Optional[int] = None
    hint_used: bool
    created_at: datetime


class SubmitTaskResult(BaseModel):
    attempt: TaskAttemptOut
    correct: bool
    score: int
    max_score: int
    explanation: str
    hint: Optional[str] = None
    unlocked_achievements: list = []
    next_task: Optional[TaskItem] = None


class TopicSkillOut(BaseModel):
    topic: str
    attempts: int
    correct: int
    mastery_pct: int
    recommended_difficulty: str
    updated_at: datetime


class PersonalizationOut(BaseModel):
    skills: list[TopicSkillOut]
    recommended_tasks: list[TaskItem]


class LearningPathStep(BaseModel):
    lesson_id: int
    lesson_title: str
    block_id: int
    topic: str
    difficulty: str
    status: str
    progress_pct: int
    mastery_pct: int
    recommended_difficulty: str
    reason: str
    next_task: Optional[TaskItem] = None


class LearningPathOut(BaseModel):
    current_focus_topic: Optional[str] = None
    current_focus_reason: Optional[str] = None
    steps: list[LearningPathStep]
