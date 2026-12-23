from fastapi import BackgroundTasks, Header, Request

from box_office.fulfilment import fulfil
from box_office.infra.payments import read_event


async def stripe_webhook(request: Request, background: BackgroundTasks, stripe_signature: str = Header()):
    event = read_event(await request.body(), stripe_signature)
    if event["type"] == "payment_intent.succeeded":
        data = event["data"]["object"]
        background.add_task(fulfil, data["metadata"]["order"], data["receipt_email"], data.get("phone"))
    return {"received": True}
