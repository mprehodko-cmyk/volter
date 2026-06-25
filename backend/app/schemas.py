from datetime import date
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class RegisterIn(BaseModel):
    login: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=4, max_length=128)
    fullname: str = Field(min_length=3, max_length=200)
    class_name: str = Field(min_length=1, max_length=32)
    birthdate: Optional[date] = None
    role: str = Field(default="student", pattern="^(student|teacher)$")  # ← добавлено


    @model_validator(mode="before")
    @classmethod
    def accept_class_alias(cls, data):
        if isinstance(data, dict) and "class" in data and "class_name" not in data:
            return {**data, "class_name": data["class"]}
        return data


class LoginIn(BaseModel):
    login: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    login: str
    fullname: str
    class_name: str
    role: str = "student"
    birthdate: Optional[date] = None
    total_points: int = 0
    current_streak: int = 0
    best_streak: int = 0