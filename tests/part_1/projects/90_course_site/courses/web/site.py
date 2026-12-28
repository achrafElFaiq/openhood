from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from openhood import openhood

from courses.web.lessons import Exams, Lessons


class Site(FastAPI):
    def __init__(self):
        super().__init__(title="Courses", description="**Learn** here.", openapi_tags=[{"name": "Exams", "description": "Every June."}])
        openhood(self)
        for controller in (Lessons, Exams):
            self.include_router(controller().build())
        self.get("/", response_class=HTMLResponse, include_in_schema=False)(self.home)
        self.router.add_event_handler("startup", self.open)

    async def home(self, request: Request):
        return "<h1>Courses</h1>"

    async def open(self):
        self.add_api_route("/news", self.news)
        self.add_api_route("/old-news", lambda: RedirectResponse("/news"), name="old", deprecated=True)

    async def news(self, since: int = 0):
        """Added when the site opens."""
        return []


site = Site()


@site.post("/contact")
async def contact(name: str = Form(), message: str = Form(...), copy: bool = Form(False)):
    return name


@site.get("/students/{student}")
@site.get("/teachers/{teacher}")
async def person(student: str = "", teacher: str = ""):
    return student or teacher


@site.get("/lessons/{lesson_id}/next", tags=["Lessons"])
async def next_lesson(lesson_id: int):
    return lesson_id + 1
