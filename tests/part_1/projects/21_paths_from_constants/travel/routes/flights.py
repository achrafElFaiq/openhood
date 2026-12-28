from datetime import date

from fastapi import APIRouter

from travel.core.paths import Section
from travel.services.airlines import AirlineClient

BASE = "/" + Section.FLIGHTS.value
FLIGHT = "/{flight_number}"

router = APIRouter(prefix=BASE, tags=[Section.FLIGHTS])
airlines = AirlineClient()
searches = {"total": 0}


@router.get("")
async def search_flights(origin: str, destination: str, day: date):
    searches["total"] += 1
    return await airlines.search(origin, destination, day)


@router.get(FLIGHT)
async def flight_status(flight_number: str):
    return await airlines.status(flight_number)


@router.get(f"{FLIGHT}/seats/{{cabin}}")
async def seats(flight_number: str, cabin: str):
    status = await airlines.status(flight_number)
    return status.get("seats", {}).get(cabin, 0)
