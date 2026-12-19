import asyncio, os
import httpx
UP = os.environ["UPSTREAM"]
T = open(os.environ["TRACE"], "a", buffering=1)

def load_order(order_id):
    T.write("load_order\n")
    total = 0
    for n in range(order_id):
        total += n
    return {"id": order_id, "total": total}

def check_stock(sku):
    T.write("check_stock\n")
    r = httpx.post(f"{UP}/stock/{sku}", json={"sku": sku}, headers={"Authorization": "Bearer made-up-token-123"})
    return r.json()["stock"]

def price(order, rate=2):
    T.write("price\n")
    return order["total"] * rate

def cheap_path(x):
    T.write("cheap_path\n")
    return x + 1

def costly_path(x):
    T.write("costly_path\n")
    return costly_step(x) * 2

def costly_step(x):
    T.write("costly_step\n")
    return x + 10

def risky(n):
    T.write("risky\n")
    raise ValueError(f"bad number {n}")

def safe(n):
    T.write("safe\n")
    try:
        return risky(n)
    except ValueError:
        return -1

def fact(n):
    T.write("fact\n")
    return 1 if n <= 1 else n * fact(n - 1)

def weird(text):
    T.write("weird\n")
    return "<img src=x onerror=window.__xss=1><b>" + text + "</b>"

async def wait(ms):
    T.write("wait\n")
    await asyncio.sleep(ms / 1000)
    return ms

def rows(n):
    T.write("rows\n")
    for i in range(n):
        yield f"row {i}\n"
