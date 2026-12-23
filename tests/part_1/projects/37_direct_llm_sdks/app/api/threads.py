from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.sse import as_events
from app.llm.claude import prompt_size, stream_summary, summarize
from app.llm.prompts import transcript
from app.schemas import Thread

router = APIRouter()


@router.post("/summary")
def thread_summary(thread: Thread):
    return {"summary": summarize(thread.messages)}


@router.post("/summary/stream")
async def thread_summary_stream(thread: Thread):
    return StreamingResponse(as_events(stream_summary(thread.messages)), media_type="text/event-stream")


@router.post("/size")
def thread_size(thread: Thread):
    return {"tokens": prompt_size(thread.messages)}


@router.post("/preview")
def thread_preview(thread: Thread):
    return {"text": transcript(thread.messages)}
