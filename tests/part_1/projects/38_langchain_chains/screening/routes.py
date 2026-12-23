from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from screening.chains import interview, scoring
from screening.chains.cleaning import clean
from screening.chains.summary import render_prompt, second_opinion, summarize
from screening.models import chat_model
from screening.schemas import Application, Batch, Resume, Score

router = APIRouter()


@router.post("/resumes/summary")
async def resume_summary(resume: Resume):
    return {"summary": await summarize(clean(resume.text))}


@router.post("/resumes/review")
def resume_review(resume: Resume):
    return {"review": second_opinion(resume.text)}


@router.post("/resumes/prompt")
def resume_prompt(resume: Resume):
    return {"prompt": render_prompt(resume.text)}


@router.post("/scores")
def create_score(application: Application) -> Score:
    return scoring.score_one(application.resume, application.job)


@router.post("/scores/batch")
def create_scores(batch: Batch) -> list[Score]:
    return scoring.score_many(batch.resumes, batch.job)


@router.post("/interview")
async def interview_questions(application: Application):
    return StreamingResponse(
        interview.stream_questions(application.resume, application.job), media_type="text/plain"
    )


@router.get("/interview/sample")
async def interview_sample(job: str = "backend developer"):
    return {"question": await interview.sample(job)}


@router.post("/rejection")
async def rejection_letter(application: Application, llm: Annotated[ChatOpenAI, Depends(chat_model)]):
    answer = await llm.ainvoke(
        [SystemMessage("Write a kind rejection letter."), HumanMessage(application.job)]
    )
    return {"letter": answer.content}
