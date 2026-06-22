from pydantic import BaseModel, ConfigDict, Field
from datetime import date
from typing import Annotated, Optional


class RegisterIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    login: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=4, max_length=128)
    fullname: str = Field(min_length=3, max_length=200)
    class_name: Annotated[
        str,
        Field(alias="class", min_length=1, max_length=32),
    ]
    birthdate: Optional[date] = None


class LoginIn(BaseModel):
    login: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    login: str
    fullname: str
    class_name: Annotated[str, Field(alias="class")]
    role: str = "student"
    birthdate: Optional[date] = None
    total_points: int = 0
    current_streak: int = 0
    best_streak: int = 0

