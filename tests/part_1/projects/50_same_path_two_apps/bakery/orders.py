ORDERS: list[dict] = []


def place(product: str, quantity: int) -> dict:
    order = {"id": len(ORDERS) + 1, "product": product, "quantity": quantity, "baked": False}
    ORDERS.append(order)
    return order


def waiting() -> list[dict]:
    return [order for order in ORDERS if not order["baked"]]
