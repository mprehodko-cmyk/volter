from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class StudentAnalyticsItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    user_id: int
    fullname: str
    class_name: Annotated[str, Field(alias="class")]
    total_points: int
    completed_lessons: int
    solved_tasks: int
    attempts: int
    accuracy_pct: int
    achievements_count: int
    current_streak: int


class ClassAnalyticsResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    class_name: Annotated[str, Field(alias="class")]
    students_count: int
    avg_points: int
    avg_accuracy_pct: int
    students: list[StudentAnalyticsItem]


class TopicAnalyticsItem(BaseModel):
    topic: str
    attempts: int
    correct: int
    accuracy_pct: int
    solved_tasks: int


class ClassTopicAnalyticsResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    class_name: Annotated[str, Field(alias="class")]
    topics: list[TopicAnalyticsItem]


class DailyAnalyticsItem(BaseModel):
    date: str
    active_students: int
    points_earned: int
    tasks_completed: int
    lessons_completed: int


class ClassTimelineAnalyticsResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    class_name: Annotated[str, Field(alias="class")]
    days: list[DailyAnalyticsItem]

