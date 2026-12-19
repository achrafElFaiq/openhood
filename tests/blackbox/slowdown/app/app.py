"""App under test. PERF_MODE: base | on | nosave | off. The call counter is the app's own ground truth."""
import asyncio, json, os, textwrap, threading
from fastapi import FastAPI, Request
import httpx
app = FastAPI()
COUNT = {"leaf": 0}
EXT = os.environ.get("PERF_EXT", "")

def leaf(i):
    COUNT["leaf"] += 1
    return i * 2

def spin(n):
    total = 0
    for i in range(n):
        total += i & 7
    return total

def one(x): return two(x) + 1
def two(x): return three(x) + 1
def three(x): return x + 1

async def wait(ms):
    await asyncio.sleep(ms / 1000)
    return ms

def handle_blob(d): return len(d["text"])

def biglist(n):
    rows = [{"id": i, "name": "row%d" % i, "v": [i, i + 1]} for i in range(n)]
    return count_rows(rows)

def count_rows(rows): return len(rows)

@app.get("/health")
def health(): return {"ok": True}
@app.get("/zero")
async def zero(): return {"ok": True}
@app.get("/zero_sync")
def zero_sync(): return {"ok": True}
@app.get("/few")
async def few(x: int = 1): return {"v": one(x)}
@app.get("/many")
async def many(n: int = 1000):
    s = 0
    for i in range(n):
        s += leaf(i)
    return {"s": s}
@app.get("/loop")
async def loop(n: int = 10000): return {"s": spin(n)}
@app.get("/lib")
async def lib(n: int = 300):
    return {"len": len(textwrap.fill("lorem ipsum dolor sit amet " * n, 60))}
@app.get("/slow")
async def slow(ms: int = 50):
    await wait(ms)
    return {"v": one(1)}
@app.get("/slow_sync")
def slow_sync(ms: int = 50):
    import time; time.sleep(ms / 1000)
    return {"v": one(1)}
@app.get("/ext")
async def ext():
    async with httpx.AsyncClient(trust_env=False) as c:
        return (await c.get(EXT)).json()
@app.post("/blob")
async def blob(body: dict): return {"n": handle_blob(body)}
@app.get("/rows")
async def rows(n: int = 1000): return {"n": biglist(n)}
@app.get("/count")
async def count(): return COUNT

mode = os.environ.get("PERF_MODE", "base")
if mode != "base":
    from openhood import openhood
    kw = {"port": int(os.environ["PERF_DASH"])}
    if mode == "nosave": kw["save"] = False
    openhood(app, **kw)
