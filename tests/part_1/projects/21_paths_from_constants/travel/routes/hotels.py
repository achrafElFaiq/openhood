from fastapi import APIRouter

from travel.core.paths import HotelPaths
from travel.services import hotels

router = APIRouter(tags=["hotels"])


@router.get(HotelPaths.SEARCH)
def search_hotels(city: str):
    return hotels.in_city(city)


@router.get(HotelPaths.DETAIL)
def hotel(hotel_id: int):
    return hotels.by_id(hotel_id)


@router.get(path=HotelPaths.ROOMS)
def rooms(hotel_id: int, nights: int = 1):
    return hotels.quote(hotel_id, nights)
