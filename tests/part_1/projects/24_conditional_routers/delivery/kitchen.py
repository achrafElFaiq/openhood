class Kitchen:
    def __init__(self):
        self.orders: dict[int, dict] = {}

    def queue(self, restaurant: str, dish: str) -> dict:
        order = {"id": len(self.orders) + 1, "restaurant": restaurant, "dish": dish}
        self.orders[order["id"]] = order
        return order

    def get(self, order_id: int) -> dict | None:
        return self.orders.get(order_id)
