"""The smallest app for each suspected defect."""
import asyncio, os
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI, OpenAI

app = FastAPI()
if os.environ.get("USE_OPENHOOD") == "1":
    from openhood import openhood
    openhood(app, port=int(os.environ["DASH_PORT"]))
opts = dict(api_key="made-up", base_url=os.environ["FAKE_OPENAI"])
aclient, client = AsyncOpenAI(**opts), OpenAI(**opts)
ask = lambda text: dict(model="m", messages=[{"role": "user", "content": text}])


@app.get("/reuse")
async def reuse(q: str):
    r = await aclient.chat.completions.create(**ask(q))
    return r.choices[0].message.content


@app.get("/two")
def two(q: str, plain: int = 0):
    h = {"Accept-Encoding": "identity"} if plain else {}
    return [r.choices[0].message.content for r in [client.chat.completions.create(**ask(q + x), extra_headers=h) for x in (" first", " second")]]


@app.get("/local")
async def local():
    return await asyncio.to_thread(sum, [1, 2, 3])


@app.get("/stream")
async def stream(q: str):
    out = ""
    s = await aclient.chat.completions.create(**ask(q), stream=True)
    async for c in s:
        out += c.choices[0].delta.content or ""
    return out


@app.get("/slow")
async def slow():
    async def ticks():
        for i in range(40):
            yield f"{i} "
            await asyncio.sleep(0.1)
    return StreamingResponse(ticks(), media_type="text/plain")
