from collections.abc import Callable

from fastapi import FastAPI
from openhood import openhood
from pydantic import BaseModel

app = FastAPI(title="Alarms", description="Home alarms.", openapi_tags=[{"name": "alarms", "description": "All of them."}])


class Alarm(BaseModel):
    room: str
    on_ring: Callable[[str], None]


class Zone(BaseModel):
    name: str


@app.post("/alarms", tags=["alarms"])
def create(alarm: Alarm):
    """Create an alarm."""
    return alarm.room


@app.get("/alarms/{alarm_id}", tags=["alarms"])
def read(alarm_id: int, full: bool = False):
    return alarm_id


@app.put("/zones/{zone_id}")
def rename(zone_id: int, zone: Zone) -> Zone:
    return zone


openhood(app)
