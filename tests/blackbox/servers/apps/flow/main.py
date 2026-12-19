import os, asyncio, json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
app = FastAPI()

def truth(kind, n):
    with open(os.environ["TRUTH"], "a") as f: f.write(f"{kind} {n} {os.getpid()}\n")

def shout(t: str) -> str:
    return t.upper()

async def ticks(n: int, gap: float, size: int, bad: int):
    sent = 0
    try:
        for i in range(n):
            if i == bad: raise RuntimeError("stream broke")
            yield (f"{i};" if not size else f"{i:08d}" * (size // 8))
            sent += 1
            await asyncio.sleep(gap)
    finally:
        truth("closed", sent)

@app.get("/loop")
async def loop(): return {}

@app.get("/ticks/{n}")
async def get_ticks(n: int, gap: float = 0.0, size: int = 0, bad: int = -1):
    truth("ticks", n)
    return StreamingResponse(ticks(n, gap, size, bad), media_type="text/event-stream")

@app.get("/plain/{n}")
def plain(n: int):
    truth("plain", n); return {"n": shout(str(n))}

@app.websocket("/ws/{n}")
async def ws(sock: WebSocket, n: int):
    truth("ws", n); count = 0
    await sock.accept()
    try:
        while True:
            m = await sock.receive()
            if m["type"] == "websocket.disconnect": truth("wsclose", count); return
            if m.get("bytes") is not None: await sock.send_bytes(m["bytes"][::-1])
            elif m["text"] == "bye": await sock.close(4001, "done"); truth("wsbye", count); return
            elif m["text"] == "crash": raise RuntimeError("ws broke")
            else: await sock.send_text(shout(m["text"]))
            count += 1
    except WebSocketDisconnect: truth("wsclose", count)

@app.websocket("/refuse")
async def refuse(sock: WebSocket):
    await sock.close(1008)

if os.environ.get("USE_OPENHOOD", "1") == "1":
    from openhood import openhood
    openhood(app, port=int(os.environ["DASH"]))
