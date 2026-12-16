import fastapi

from app import actions, classify, knowledge
from app.models import Reply, Ticket

app = fastapi.FastAPI(title="Support triage")


@app.post("/tickets")
async def open_ticket(ticket: Ticket) -> Reply:
    if ticket.is_empty():
        return actions.reject("empty ticket")

    category = classify.by_keyword(ticket.text) or await classify.by_model(ticket.text)

    match category:
        case "billing":
            return await actions.open_refund(ticket)
        case "outage" | "bug":
            return await actions.page_engineer(ticket, urgent=category == "outage")
        case "question":
            found = await knowledge.search(ticket.text)
            return actions.answer(found) if found else actions.queue_for_human(ticket)
        case _:
            return actions.queue_for_human(ticket)


@app.post("/tickets/{ticket_id}/close")
async def close_ticket(ticket_id: int, rating: int | None = None):
    try:
        ticket = actions.take(ticket_id)
    except KeyError:
        return actions.reject("unknown ticket")
    else:
        if rating is not None and rating < 3:
            await actions.page_engineer(ticket, urgent=False)
    finally:
        actions.count("close")
    return actions.answer("closed")


@app.post("/tickets/bulk")
async def open_many(tickets: list[Ticket]):
    replies = []
    for ticket in tickets:
        if len(ticket.text) > 10_000:
            actions.count("too_long")
            continue
        replies.append(await open_ticket(ticket))
    else:
        actions.count("bulk")
    return replies


@app.get("/tickets/waiting")
def waiting(detailed: bool = False):
    return [actions.describe(ticket) if detailed else ticket.text for ticket in actions.WAITING.values()]


@app.get("/knowledge")
async def browse(q: str | None = None, source: str = "local"):
    if q is None:
        return knowledge.titles()
    if source == "local":
        return knowledge.scan(q)
    elif source == "wiki":
        return await knowledge.search_wiki(q)
    raise fastapi.HTTPException(400, "source is local or wiki")
