def stay_price(rate: float, nights: int) -> float:
    discount = 0.1 if nights >= 7 else 0
    return round(rate * nights * (1 - discount), 2)
