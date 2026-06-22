from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class LeaderboardItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    rank: int
    user_id: int
    fullname: str
    class_name: Annotated[str, Field(alias="class")]
    total_points: int
    completed_lessons: int
    solved_tasks: int
    achievements_count: int
    current_streak: int


class LeaderboardResponse(BaseModel):
    scope: str
    current_user_rank: int | None = None
    items: list[LeaderboardItem]


class RatingSummary(BaseModel):
    total_points: int
    class_rank: int | None = None
    global_rank: int | None = None
    completed_lessons: int
    solved_tasks: int
    achievements_count: int
    current_streak: int
    best_streak: int

