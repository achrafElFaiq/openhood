from shop.stock import Stock, supplier_price
from tools.commands import CommandApp

app = CommandApp("stockctl")


@app.get("/items")
def items():
    for sku, product in Stock().items.items():
        print(sku, product["left"])


@app.post("/reprice")
def reprice():
    for sku in Stock().items:
        print(sku, supplier_price(sku))


if __name__ == "__main__":
    app.run()
