import os
from enum import Enum
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile, WebSocket
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field, SecretStr
import services as s

app = FastAPI(title="Shop", openapi_tags=[{"name": "orders", "description": "Everything about orders"}, {"name": "paths"}, {"name": "errors"}])

class Mode(str, Enum):
    cheap = "cheap"
    costly = "costly"

class Item(BaseModel):
    sku: str = Field(examples=["A-1"])
    qty: int = Field(1, ge=1, le=99)

class OrderIn(BaseModel):
    customer: str = Field(max_length=40, description="Who buys")
    items: list[Item]
    note: str | None = None

class OrderOut(BaseModel):
    count: int
    stock: int

class Tree(BaseModel):
    name: str
    children: list["Tree"] = []

@app.get("/orders/{order_id}", tags=["orders"], summary="Read one order")
def read_order(order_id: int, verbose: bool = False):
    """Reads an order and its `total`."""
    order = s.load_order(order_id)
    return {**order, "price": s.price(order)}

@app.post("/orders", tags=["orders"], response_model=OrderOut)
def create_order(order: OrderIn):
    """Creates an order."""
    stock = 0
    for it in order.items:
        stock += s.check_stock(it.sku)
    return OrderOut(count=len(order.items), stock=stock)

@app.put("/orders/{order_id}", tags=["orders"], deprecated=True)
def replace_order(order_id: int):
    return {"id": order_id}

@app.patch("/orders/{order_id}", tags=["orders"])
def patch_order(order_id: int):
    return {"id": order_id}

@app.delete("/orders/{order_id}", tags=["orders"], status_code=204)
def delete_order(order_id: int):
    return None

@app.get("/variant", tags=["paths"])
def variant(mode: Mode, x: int = 1):
    if mode == Mode.cheap:
        return {"value": s.cheap_path(x)}
    return {"value": s.costly_path(x)}

@app.get("/fact/{n}", tags=["paths"])
def factorial(n: int):
    return {"value": s.fact(n)}

@app.get("/slow", tags=["paths"])
async def slow(ms: int = 300):
    return {"waited": await s.wait(ms)}

@app.get("/stream", tags=["paths"])
def stream(n: int = 5):
    return StreamingResponse(s.rows(n), media_type="text/plain")

@app.get("/weird", tags=["paths"])
def weird(text: str):
    return {"html": s.weird(text), "unicode": "é 漢字 🎈"}

@app.get("/crash", tags=["errors"])
def crash(n: int = 3):
    return s.risky(n)

@app.get("/handled", tags=["errors"])
def handled(n: int = 3):
    return {"value": s.safe(n)}

@app.get("/missing", tags=["errors"])
def missing():
    raise HTTPException(404, "nothing here")

@app.get("/page", response_class=HTMLResponse)
def page():
    return "<h1>Hello</h1>"

@app.post("/upload")
async def upload(file: UploadFile = File(...), title: str = Form("x")):
    return {"size": len(await file.read()), "title": title}

@app.get("/secret")
def secret(x_api_key: str = Header(...), pin: SecretStr | None = None):
    return {"length": len(x_api_key)}

@app.post("/tree")
def tree(t: Tree):
    return t

@app.get("/a/very/long/path/that/goes/on/and/on/{with_a_long_parameter_name}/and/then/some/more/segments/to/overflow")
def a_function_with_an_extremely_long_name_that_will_probably_not_fit_in_a_card(with_a_long_parameter_name: str):
    return {"ok": with_a_long_parameter_name}

@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept(); await sock.send_text("hi"); await sock.close()

if os.environ.get("WITH_OPENHOOD") == "1":
    from openhood import openhood
    openhood(app, port=int(os.environ["DASH_PORT"]))
