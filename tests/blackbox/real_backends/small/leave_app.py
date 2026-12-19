import asyncio, os
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from openhood import openhood
app = FastAPI()
async def items():
    for i in range(20): yield f"{i}\n"; await asyncio.sleep(0.1)
@app.get("/stream")
async def stream(): return StreamingResponse(items(), media_type="text/plain")
@app.get("/slow")
async def slow(): await asyncio.sleep(1); return {"ok": True}
openhood(app, port=int(os.environ["OH_PORT"]))
