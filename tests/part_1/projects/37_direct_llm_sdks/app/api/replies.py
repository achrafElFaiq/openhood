from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.api.sse import as_events
from app.llm import gpt
from app.llm.usage import completions
from app.schemas import Ticket

router = APIRouter()


@router.post("")
async def create_reply(ticket: Ticket):
    return {"reply": await gpt.draft(ticket.subject, ticket.body, ticket.tone)}


@router.post("/category")
def categorize(ticket: Ticket):
    if gpt.is_flagged(ticket.body):
        raise HTTPException(422, "ticket rejected")
    return {"category": gpt.classify(ticket.subject, ticket.body)}


@router.post("/stream")
async def stream_reply(ticket: Ticket):
    return StreamingResponse(
        as_events(gpt.draft_tokens(ticket.subject, ticket.body)),
        media_type="text/event-stream",
    )


@router.get("/usage")
def usage_total():
    return {"tokens": completions.total()}
