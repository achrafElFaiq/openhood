import os

from fastapi import BackgroundTasks
from pydantic import BaseModel

from station import influx
from station.alerts import raise_if_extreme


class Reading(BaseModel):
    sensor: str
    celsius: float


async def latest(limit: int = 10):
    return await influx.query(f'from(bucket: "weather") |> limit(n: {limit})')


async def ingest(reading: Reading, background: BackgroundTasks):
    background.add_task(influx.store, reading.sensor, reading.celsius)
    raise_if_extreme(reading.sensor, reading.celsius, float(os.environ.get("MAX_CELSIUS", "45")))
    return {"accepted": True}


async def average(sensor: str):
    rows = await influx.query(f'from(bucket: "weather") |> filter(fn: (r) => r.sensor == "{sensor}")')
    return {"sensor": sensor, "average": mean([row["value"] for row in rows])}


def mean(values):
    return sum(values) / len(values) if values else None
