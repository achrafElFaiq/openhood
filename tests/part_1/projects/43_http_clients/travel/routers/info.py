import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from travel.clients import TrainsClient, geocoding, weather
from travel.dependencies import get_trains

router = APIRouter()


@router.get("/weather")
def compare_weather(city: Annotated[list[str], Query()]):
    if len(city) == 1:
        return {city[0]: weather.forecast(city[0])}
    return weather.forecasts(city)


@router.get("/weather/link")
def weather_link(city: str):
    return {"url": weather.forecast_link(city)}


@router.get("/radar/{city}")
async def radar(city: str):
    return StreamingResponse(weather.radar_image(city), media_type="image/png")


@router.get("/cities/{city}")
async def describe_city(city: str):
    position = await geocoding.locate(city)
    country = await asyncio.to_thread(geocoding.country_of, city)
    return {"position": position, "country": country}


@router.get("/stations/{station}")
async def departures(station: str, trains: Annotated[TrainsClient, Depends(get_trains)]):
    return await trains.timetable(station)
