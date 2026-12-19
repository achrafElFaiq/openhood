import os, asyncio, socket
import httpx, requests
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse, Response
from pydantic import BaseModel
from openhood import openhood
from cdriver import CConn

app = FastAPI()

class Item(BaseModel):
    name: str
    price: float

def c_level():
    return "c"

def b_level(v):
    return c_level() + str(v)

def a_level(v):
    first = b_level(v)
    return first + "a"

@app.get("/items/{item_id}")
def get_item(item_id: int, q: str = "none"):
    return {"item_id": item_id, "q": q}

@app.post("/items")
def create_item(item: Item):
    total = item.price * 2
    return {"name": item.name, "total": total}

@app.get("/nested")
def nested():
    out = a_level(1)
    return {"out": out}

async def async_helper(n):
    await asyncio.sleep(0.01)
    return n + 100

@app.get("/async")
async def async_route():
    got = await async_helper(5)
    return {"got": got}

def gen_numbers(n):
    for i in range(n):
        yield f"chunk{i}\n"

@app.get("/stream")
def stream():
    return StreamingResponse(gen_numbers(3), media_type="text/plain")

class Calc:
    def __init__(self, base):
        self.base = base
    def add(self, k):
        return self.base + k

@app.get("/method")
def method_route():
    c = Calc(10)
    res = c.add(5)
    return {"res": res}

def square(v):
    return v * v

@app.get("/multi")
def multi():
    s = square(1) + square(2) + square(3)
    return {"s": s}

def fact(n):
    if n <= 1:
        return 1
    return n * fact(n - 1)

@app.get("/recur/{n}")
def recur(n: int):
    return {"f": fact(n)}

def var_work():
    x = 5  # L:x5
    x = 7  # L:x7
    acc = 0
    for i in range(3):  # L:loop
        acc = acc + i * 10  # L:accline
    return x + acc

@app.get("/vars")
def vars_route():
    return {"v": var_work()}

def explode():
    raise ValueError("boom-unhandled")  # L:raise

@app.get("/boom")
def boom():
    return explode()

def careful():
    try:
        int("abc")  # L:handled
    except ValueError:
        return "recovered"

@app.get("/handled")
def handled():
    return {"r": careful()}

@app.get("/http409")
def http409():
    raise HTTPException(status_code=409, detail="conflict-detail")

def with_secret(user, password):
    api_key = "sk-live-ABCDEF1234567890"
    token_len = len(password) + len(api_key)
    return token_len

@app.get("/secret")
def secret():
    return {"n": with_secret("bob", "hunter2-PLAINPW")}

FAKE = "http://127.0.0.1:9150"

def call_httpx_sync(rid):
    r = httpx.post(FAKE + "/echo", json={"rid": rid})  # L:httpx_sync
    return r.json()["echo_body"]

@app.get("/ext/httpx_sync")
def ext_httpx_sync(rid: str):
    return {"b": call_httpx_sync(rid)}

async def call_httpx_async(rid):
    async with httpx.AsyncClient() as cl:
        r = await cl.post(FAKE + "/echo", json={"rid": rid})  # L:httpx_async
    return r.json()["echo_body"]

@app.get("/ext/httpx_async")
async def ext_httpx_async(rid: str):
    return {"b": await call_httpx_async(rid)}

def call_requests(rid):
    r = requests.post(FAKE + "/echo", json={"rid": rid})  # L:requests
    return r.json()["echo_body"]

@app.get("/ext/requests")
def ext_requests(rid: str):
    return {"b": call_requests(rid)}

def call_socket(rid):
    s = socket.create_connection(("127.0.0.1", 9161))
    s.sendall(("SOCK-" + rid).encode())  # L:socket_send
    data = s.recv(1000)  # L:socket_recv
    s.close()
    return data.decode()

@app.get("/ext/socket")
def ext_socket(rid: str):
    return {"b": call_socket(rid)}

def call_auth(rid):
    r = httpx.get(FAKE + "/auth", headers={"Authorization": "Bearer SUPERSECRET-TOKEN-XYZ"})  # L:auth
    return r.json()["auth_seen"]

@app.get("/ext/auth")
def ext_auth(rid: str):
    return {"seen": call_auth(rid)}

def call_gzip():
    r = httpx.get(FAKE + "/gzip")  # L:gzip
    return r.json()["echo_path"]

@app.get("/ext/gzip")
def ext_gzip():
    return {"p": call_gzip()}

def call_c(rid):
    conn = CConn(9162)
    out = conn.query(("CQ-" + rid).encode())  # L:cq
    conn.close()
    return out.decode()

@app.get("/ext/c")
def ext_c(rid: str):
    return {"b": call_c(rid)}

@app.post("/echo_raw")
async def echo_raw(payload: bytes = b""):
    return Response(content=payload, media_type="application/octet-stream")

from fastapi import Request
@app.post("/bin")
async def bin_route(request: Request):
    body = await request.body()
    return Response(content=body[::-1], media_type="application/octet-stream")

@app.post("/big")
async def big(request: Request):
    body = await request.json()
    return {"n": len(body["data"]), "head": body["data"][:10]}

if os.environ.get("NO_OPENHOOD_CALL") != "1":
    openhood(app, port=int(os.environ.get("DASH_PORT", "9101")), save=os.environ.get("SAVE", "1") == "1")
