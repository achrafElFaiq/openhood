from enum import Enum

from travel.core.config import settings

API_PREFIX = f"{settings.api_root}/v{settings.api_version}"


class Section(str, Enum):
    FLIGHTS = "flights"
    HOTELS = "hotels"


class HotelPaths:
    SEARCH = "/search"
    DETAIL = "/{hotel_id}"
    ROOMS = DETAIL + "/rooms"
