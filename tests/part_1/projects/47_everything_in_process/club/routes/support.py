from fastapi import APIRouter
from pydantic import BaseModel

from club import assistant, topics

router = APIRouter()


class Message(BaseModel):
    text: str


@router.post("/questions")
def ask(message: Message):
    return {"answer": assistant.reply(message.text)}


@router.post("/topics")
def classify(message: Message):
    return {"topic": topics.predict_topic(message.text)}
