import asyncio, os
from fastapi import FastAPI
from openhood import openhood
app = FastAPI()
async def numbers():
    yield 1
    yield 2
async def wait(x): return await x
async def fail(): raise ValueError("no")
async def wait_fail(): return await fail()
@app.get("/drain")
async def drain():
    it, out = numbers(), []
    while True:
        try: out.append(await wait(anext(it)))
        except StopAsyncIteration: break
    return out
@app.get("/handled")
async def handled():
    try: await wait_fail()
    except ValueError: return "ok"
def get_api_key():
    api_key = os.environ["SERVICE_KEY"]
    return api_key
@app.get("/key")
def key():
    k = get_api_key()
    return {"length": len(k)}
async def worker(q):
    total = 0
    while True: total += await q.get()
@app.get("/worker")
async def start_worker():
    q = asyncio.Queue(); t = asyncio.create_task(worker(q)); q.put_nowait(1); await asyncio.sleep(0.05); app.state.t = t
    return {"ok": True}
openhood(app, port=int(os.environ["OH_PORT"]))
