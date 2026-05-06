from pydantic import BaseModel, Field
from datetime import date
from typing import Optional


class RegisterIn(BaseModel):
    login: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=4, max_length=128)
    fullname: str = Field(min_length=3, max_length=200)
    class_name: str = Field(alias="class", min_length=1, max_length=32)
    birthdate: Optional[date] = None

    class Config:
        populate_by_name = True


class LoginIn(BaseModel):
    login: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: int
    login: str
    fullname: str
    class_name: str = Field(alias="class")
    birthdate: Optional[date] = None

    class Config:
        populate_by_name = True
