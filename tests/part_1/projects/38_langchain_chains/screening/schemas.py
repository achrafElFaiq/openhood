from pydantic import BaseModel, Field


class Resume(BaseModel):
    text: str


class Application(BaseModel):
    resume: str
    job: str


class Batch(BaseModel):
    resumes: list[str]
    job: str


class Score(BaseModel):
    value: int = Field(description="0 to 100")
    reason: str
