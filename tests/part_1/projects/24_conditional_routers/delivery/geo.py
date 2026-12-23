from math import hypot

import redis.asyncio as redis

positions = redis.from_url("redis://geo.test/0")


async def courier_position(courier_id: str) -> tuple[float, float]:
    found = await positions.hgetall(f"courier:{courier_id}")
    return float(found[b"lat"]), float(found[b"lon"])


def distance_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    return round(hypot(a[0] - b[0], a[1] - b[1]) * 111, 1)
