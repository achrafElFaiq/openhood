from typing import Annotated, Literal

from fastapi import Cookie, Depends, FastAPI, Form, Header, Query
from openhood import openhood
from pydantic import BaseModel, Field

app = FastAPI(title="Job board")


class Page(BaseModel):
    number: int = Field(1, ge=1)
    size: int = 20


class Search(Page):
    model_config = {"extra": "forbid"}

    text: str
    sort: Literal["date", "pay"] = "date"
    skills: list[str] = Field(default_factory=list, alias="skill")
    city: str | None = None


class Client(BaseModel):
    x_client: str
    user_agent: str | None = None
    x_retry: int = 0


class Session(BaseModel):
    session_id: str
    tracker: str | None = None


class Application(BaseModel):
    name: str
    years: int = 0
    links: list[str] = []


@app.get("/jobs")
def search_jobs(search: Annotated[Search, Query()], client: Annotated[Client, Header()], session: Annotated[Session, Cookie()]):
    return search


@app.post("/jobs/{job}/applications")
def apply(job: int, application: Annotated[Application, Form()]):
    return application


def paging(page: Annotated[Page, Query()]):
    return page


@app.get("/companies")
def companies(page: Annotated[Page, Depends(paging)]):
    return page


@app.get("/companies/top")
def top_companies(page: Annotated[Page | None, Query()] = None):
    return page


@app.get("/salaries")
def salaries(page: Annotated[Page, Query()], country: str = "FR"):
    return page


openhood(app)
