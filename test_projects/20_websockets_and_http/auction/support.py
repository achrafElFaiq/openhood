from typing import Annotated

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketException, status
from litellm import acompletion

router = APIRouter()

TOKENS = {"test-token": "guest"}


async def ws_user(token: Annotated[str | None, Query()] = None) -> str:
    user = TOKENS.get(token or "")
    if user is None:
        raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION)
    return user


async def suggest(question: str) -> str:
    result = await acompletion(model="gpt-4o-mini", messages=[{"role": "user", "content": question}])
    return result.choices[0].message.content


@router.websocket("/chat")
async def support_chat(websocket: WebSocket, user: Annotated[str, Depends(ws_user)]):
    await websocket.accept()
    async for question in websocket.iter_text():
        await websocket.send_text(f"{user}: {await suggest(question)}")


@router.get("/chat")
async def chat_help():
    return {"usage": "Open a websocket on this address with ?token="}
