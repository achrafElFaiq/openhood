from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from src.assistant.llm import answer, stream_answer
from src.assistant.threads import ThreadStore

router = APIRouter()


class Message(BaseModel):
    content: str


@router.get("")
async def history(thread_id: str):
    return ThreadStore.get(thread_id)


@router.post("")
async def send(thread_id: str, message: Message):
    messages = ThreadStore.append(thread_id, "user", message.content)
    if messages is None:
        raise HTTPException(status_code=404, detail="Thread not found")
    reply = await answer(messages)
    ThreadStore.append(thread_id, "assistant", reply)
    return {"content": reply}


@router.post("/stream")
async def stream(thread_id: str, message: Message):
    messages = ThreadStore.append(thread_id, "user", message.content) or []
    return StreamingResponse(stream_answer(messages), media_type="text/event-stream")
