import requests


class Stock:
    def __init__(self):
        self.items = {"mug-01": {"name": "Mug", "left": 12}}

    def get(self, sku):
        return self.items.get(sku)

    def put(self, sku, product):
        self.items[sku] = product


def supplier_price(sku):
    response = requests.get(f"https://supplier.test/prices/{sku}", timeout=5)
    return response.json()["price"]
