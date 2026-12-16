from math import hypot


def is_visible(listing: dict) -> bool:
    return not listing.get("hidden", False)


def popularity(listing: dict) -> float:
    return listing.get("bookings", 0) * weight(listing)


def weight(listing: dict) -> float:
    return 1.5 if listing.get("verified") else 1.0


def distance(listing: dict, origin: tuple[float, float]) -> float:
    return hypot(listing["latitude"] - origin[0], listing["longitude"] - origin[1])
