from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from ops import agent

router = APIRouter(prefix="/chat")


class Question(BaseModel):
    text: str


@router.post("")
async def ask(question: Question):
    return {"answer": await agent.answer(question.text)}


@router.websocket("/live")
async def live(socket: WebSocket):
    await socket.accept()
    try:
        while True:
            await socket.send_text(await agent.answer(await socket.receive_text()))
    except WebSocketDisconnect:
        return
