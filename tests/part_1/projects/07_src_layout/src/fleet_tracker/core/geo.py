from math import asin, cos, radians, sin, sqrt


def haversine(a: float) -> float:
    return sin(a / 2) ** 2


def distance_km(start: tuple[float, float], end: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (*start, *end))
    h = haversine(lat2 - lat1) + cos(lat1) * cos(lat2) * haversine(lon2 - lon1)
    return 2 * 6371 * asin(sqrt(h))
