import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool

from travel.clients import FlightsClient, hotels
from travel.dependencies import get_flights

router = APIRouter()

Flights = Annotated[FlightsClient, Depends(get_flights)]


@router.get("/options")
async def trip_options(origin: str, destination: str, flights: Flights):
    offers, rooms = await asyncio.gather(
        flights.search(origin, destination),
        run_in_threadpool(hotels.search, destination),
    )
    return {"flights": offers, "hotels": rooms}


@router.post("/flights/{offer_id}/hold")
async def hold_flight(offer_id: str, flights: Flights):
    return {"reference": await flights.hold(offer_id)}


@router.post("/hotels/{hotel_id}")
def book_hotel(hotel_id: str, nights: int = 1):
    return {"confirmation": hotels.book(hotel_id, nights)}
