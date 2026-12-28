from travel.services.pricing import stay_price

HOTELS = {1: {"name": "Le Phare", "city": "Brest", "rate": 90}, 2: {"name": "Bellecour", "city": "Lyon", "rate": 120}}


def in_city(city: str):
    return [hotel for hotel in HOTELS.values() if hotel["city"] == city]


def by_id(hotel_id: int):
    return HOTELS.get(hotel_id)


def quote(hotel_id: int, nights: int):
    hotel = by_id(hotel_id)
    return {"price": stay_price(hotel["rate"], nights) if hotel else None}
