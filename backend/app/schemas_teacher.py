from pydantic import BaseModel


class StudentAnalyticsItem(BaseModel):
    user_id: int
    fullname: str
    class_name: str
    total_points: int
    completed_lessons: int
    solved_tasks: int
    attempts: int
    accuracy_pct: int
    achievements_count: int
    current_streak: int


class ClassAnalyticsResponse(BaseModel):
    class_name: str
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
    class_name: str
    topics: list[TopicAnalyticsItem]


class DailyAnalyticsItem(BaseModel):
    date: str
    active_students: int
    points_earned: int
    tasks_completed: int
    lessons_completed: int


class ClassTimelineAnalyticsResponse(BaseModel):
    class_name: str
    days: list[DailyAnalyticsItem]

