from collections import Counter

import httpx

from app.models import Reply, Ticket

WAITING: dict[int, Ticket] = {}
COUNTS: Counter[str] = Counter()


def count(name: str) -> None:
    COUNTS[name] += 1


def reject(reason: str) -> Reply:
    count("rejected")
    return Reply(status="rejected", message=reason)


def answer(message: str) -> Reply:
    return Reply(status="answered", message=message)


def queue_for_human(ticket: Ticket) -> Reply:
    WAITING[ticket.id] = ticket
    return Reply(status="waiting")


def take(ticket_id: int) -> Ticket:
    return WAITING.pop(ticket_id)


def describe(ticket: Ticket) -> dict:
    return {"id": ticket.id, "customer": ticket.customer, "length": len(ticket.text)}


async def open_refund(ticket: Ticket) -> Reply:
    status = await _post("http://billing.test/refunds", {"customer": ticket.customer})
    return Reply(status="refund", message=str(status)) if status < 400 else queue_for_human(ticket)


async def page_engineer(ticket: Ticket, urgent: bool) -> Reply:
    target = "pager" if urgent else "tracker"
    while await _post(f"http://{target}.test/alerts", {"text": ticket.text}) == 503:
        count("alert_retry")
    return Reply(status="escalated")


async def _post(url: str, body: dict) -> int:
    async with httpx.AsyncClient() as client:
        return (await client.post(url, json=body)).status_code
