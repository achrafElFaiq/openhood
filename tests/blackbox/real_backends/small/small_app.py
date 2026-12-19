import asyncio, os
from dataclasses import dataclass, field
import httpx
from fastapi import FastAPI
from openhood import openhood
from openai import AsyncOpenAI
from pydantic import BaseModel
app = FastAPI(); S = os.environ["SRV"]
@dataclass
class State:
    text: str = "hi"; tags: list = field(default_factory=list); opt: str | None = None; n: int = 0; d: dict = field(default_factory=dict)
class Out(BaseModel):
    answer: str = "a"; items: list[str] = []; note: str | None = None
def show(s: State) -> Out: return Out()
async def call(path):
    async with httpx.AsyncClient(follow_redirects=True, trust_env=False) as c:
        r = await c.get(S + path)
        return r.text
def call_sync(path):
    with httpx.Client(follow_redirects=True, trust_env=False) as c:
        r = c.get(S + path)
        return r.text
@app.get("/fields")
def fields(): return show(State())
@app.get("/one")
async def one(): return {"t": await call("/json")}
@app.get("/one-sync")
def one_sync(): return {"t": call_sync("/json")}
@app.get("/two")
async def two(): return {"t": await call("/redirect")}
@app.get("/two-sync")
def two_sync(): return {"t": call_sync("/redirect")}
@app.get("/thread")
async def thread(): return {"t": await asyncio.to_thread(len, "abc")}
@app.get("/thread-http")
async def thread_http(): return {"t": (await asyncio.to_thread(httpx.get, S + "/json", trust_env=False)).text}
@app.get("/openai")
async def openai_(): return {"t": (await AsyncOpenAI(api_key="made-up", base_url=S + "/v1", max_retries=0).models.list()).data}
openhood(app, port=int(os.environ["OH_PORT"]))
