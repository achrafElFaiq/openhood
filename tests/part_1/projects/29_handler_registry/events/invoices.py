import httpx
from ledger import record
from registry import register

SLACK_HOOK = "http://hooks.test/billing"


def _euros(cents: int) -> str:
    return f"{cents / 100:.2f} EUR"


@register("invoice.paid")
def on_paid(data: dict) -> dict:
    return record("invoice", data["amount"])


@register("invoice.payment_failed", "invoice.overdue")
async def on_problem(data: dict) -> str:
    text = f"invoice {data['id']} needs attention: {_euros(data['amount'])}"
    async with httpx.AsyncClient() as client:
        await client.post(SLACK_HOOK, json={"text": text})
    return text
