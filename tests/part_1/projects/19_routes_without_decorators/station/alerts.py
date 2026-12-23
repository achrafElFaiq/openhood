from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import PlainTextResponse

ALERTS = []


def raise_if_extreme(sensor, celsius, limit):
    if celsius > limit:
        ALERTS.append({"sensor": sensor, "celsius": celsius, "seen": False})


def list_alerts():
    return ALERTS


def acknowledge(alert_id: int):
    if alert_id >= len(ALERTS):
        raise HTTPException(status_code=404)
    ALERTS[alert_id]["seen"] = True
    return ALERTS[alert_id]


async def ping(request: Request):
    return PlainTextResponse("pong")
