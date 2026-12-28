from typing import Annotated

from fastapi import APIRouter, Depends

from handbook.answers import AnswerService
from handbook.faq import faq

router = APIRouter()

Answers = Annotated[AnswerService, Depends()]


@router.get("/answers")
async def ask(q: str, service: Answers):
    return await service.answer(q)


@router.get("/passages")
async def passages(q: str, service: Answers):
    return await service.retrieve(q)


@router.get("/faq")
def faq_search(q: str):
    return {"matches": faq.closest(q)}
