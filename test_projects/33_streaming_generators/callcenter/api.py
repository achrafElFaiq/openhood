from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .assistant import answer, as_events
from .exports import csv_lines, read_calls
from .live import QueueTicker
from .recordings import audio_chunks, probe
from .tracing import Timer, span

api = FastAPI(title="Call center")


class Question(BaseModel):
    text: str


@api.post("/assistant")
async def ask(question: Question):
    return StreamingResponse(as_events(answer(question.text)), media_type="text/event-stream")


@api.get("/exports/calls.csv")
def export_calls(day: str):
    with span("export"):
        lines = csv_lines(read_calls(day))
    return StreamingResponse(lines, media_type="text/csv")


@api.get("/recordings/{call_id}")
async def recording(call_id: str):
    with Timer("probe") as timer:
        size = await probe(call_id)
    return StreamingResponse(
        audio_chunks(call_id),
        media_type="audio/wav",
        headers={"x-size": str(size), "x-probe-time": timer.text},
    )


@api.get("/queue/live")
async def live_queue(ticks: int = 5):
    async def lines():
        async for waiting in QueueTicker(ticks):
            yield f"{waiting}\n"

    return StreamingResponse(lines())


@api.get("/queue/history")
def queue_history(hours: int = 24):
    return StreamingResponse(f"{hour}:{hour % 7}\n" for hour in range(hours))
