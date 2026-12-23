import json
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, File, Header, Query, Request, UploadFile, WebSocket
from fastapi.responses import StreamingResponse

from assistant import config
from assistant.schemas import ChatRequest, Thread, ToolResult

chat = APIRouter(tags=["chat"])
threads = APIRouter(prefix="/threads", tags=["threads"])


async def session(sid: Annotated[str | None, Cookie()] = None, authorization: str = Header()):
    return sid


Session = Annotated[str, Depends(session)]


@chat.post("/chat", response_class=StreamingResponse, responses={429: {"description": "Too many"}})
async def stream_chat(body: ChatRequest, session: Session, tasks: BackgroundTasks, request: Request):
    """Answer word by word."""

    async def words():
        for word in ("hello", "world"):
            yield json.dumps({"delta": word}) + "\n"

    return StreamingResponse(words(), media_type="application/x-ndjson")


@chat.post("/chat/sync")
async def answer(body: ChatRequest, session: Session, temperature: Annotated[float, Query(ge=0, le=2)] = 0.7):
    return {}


@chat.websocket("/chat/live")
async def live(ws: WebSocket, session: Session, model: str = config.MODELS[0]):
    await ws.accept()


@threads.get("")
async def list_threads(session: Session, archived: bool | None = None) -> list[Thread]:
    return []


@threads.post("")
async def create_thread(session: Session, thread: Thread | None = None) -> Thread:
    return thread or Thread(id="1")


@threads.get("/{thread_id}")
async def read_thread(thread_id: str, session: Session) -> Thread:
    return Thread(id=thread_id)


@threads.delete("/{thread_id}", status_code=204)
async def delete_thread(thread_id: str, session: Session) -> None: ...


@threads.post("/{thread_id}/tools/{call_id}")
async def tool_result(thread_id: str, call_id: str, results: list[ToolResult], session: Session):
    return len(results)


async def transcribe(audio: UploadFile, language: Annotated[str | None, Query()] = None):
    """Voice to text."""
    return ""


async def draw(prompt: str):
    return ""


async def index_files(files: Annotated[list[UploadFile], File(description="PDF only")]):
    return len(files)
