from functools import lru_cache

from travel.clients import FlightsClient, TrainsClient


@lru_cache
def get_flights() -> FlightsClient:
    return FlightsClient(token="test-token")


@lru_cache
def get_trains() -> TrainsClient:
    return TrainsClient("test-token", timeout=3)
