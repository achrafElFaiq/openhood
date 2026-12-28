from __future__ import annotations

from typing import Annotated, Optional

from fastapi import Depends, Form, Query, UploadFile
from pydantic import BaseModel, Field

from courses.web.controllers import Controller, action


class Lesson(BaseModel):
    title: str
    minutes: int = Field(30, gt=0)


class Answers(BaseModel):
    student: str
    choices: list[int] = []


class Filter:
    def __init__(self, level: int = 1, q: Annotated[Optional[str], Query(alias="search")] = None):
        self.level = level


class Lessons(Controller):
    prefix = "/lessons"

    @action("GET", "")
    async def index(self, filter: Annotated[Filter, Depends()]):
        return []

    @action("POST", "", status_code=201)
    async def create(self, lesson: Lesson):
        return lesson

    @action("PUT", "/{lesson_id}/video")
    async def video(self, lesson_id: int, video: UploadFile, subtitles: Annotated[bool, Form()] = False):
        return lesson_id

    @action("POST", "/{lesson_id}/answers", summary="Send the answers")
    async def answer(self, lesson_id: int, answers: Annotated[Answers, Form()]):
        return answers


class Exams(Lessons):
    prefix = "/exams"

    @action("GET", "")
    async def index(self, year: int):
        """Exams of one year."""
        return []

    video = None
