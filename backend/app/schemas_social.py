from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class CreateThreadIn(BaseModel):
    lesson_id: int | None = None
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=1, max_length=4000)


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)


class DiscussionMessageOut(BaseModel):
    id: int
    thread_id: int
    author_id: int
    author_name: str
    body: str
    created_at: datetime


class DiscussionThreadOut(BaseModel):
    id: int
    lesson_id: int | None = None
    author_id: int
    author_name: str
    title: str
    messages_count: int
    created_at: datetime


class DiscussionThreadDetail(DiscussionThreadOut):
    messages: list[DiscussionMessageOut]


class CreateAssignmentIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    class_name: Annotated[
        str,
        Field(alias="class", min_length=1, max_length=32),
    ]
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=4000)
    due_at: datetime | None = None


class AssignmentOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    class_name: Annotated[str, Field(alias="class")]
    title: str
    description: str
    created_by: int
    due_at: datetime | None = None
    created_at: datetime


class SubmitAssignmentIn(BaseModel):
    body: str = Field(min_length=1, max_length=8000)


class SubmissionOut(BaseModel):
    id: int
    assignment_id: int
    user_id: int
    body: str
    status: str
    submitted_at: datetime

