"""A WebSocket is one request, from its opening to its end."""
import asyncio
from typing import Annotated

from fastapi import Depends, FastAPI, WebSocket, WebSocketDisconnect
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


def leaf(caller):
    return ran("leaf", caller)


async def answer(caller, socket, text):
    me = ran("answer", caller)
    await socket.send_text(f"{text} {leaf(me)}")


@app.websocket("/echo/{name}")
async def echo(socket: WebSocket, name: str):
    """Until the visitor leaves."""
    me = ran("echo", name)
    await socket.accept()
    try:
        while True:
            await answer(me, socket, await socket.receive_text())
    except WebSocketDisconnect:
        leaf(me)


def visitor(name: str):
    return ran("visitor", name)


async def reads(caller, socket, queue):
    me = ran("reads", caller)
    async for text in socket.iter_text():
        leaf(me)
        await queue.put(text)
    await queue.put(None)


async def writes(caller, socket, queue):
    me = ran("writes", caller)
    while text := await queue.get():
        await answer(me, socket, text)


@app.websocket("/two_tasks/{name}")
async def two_tasks(socket: WebSocket, name: str, who: Annotated[str, Depends(visitor)]):
    me = ran("two_tasks", name)
    await socket.accept()
    queue = asyncio.Queue()
    await asyncio.gather(reads(me, socket, queue), writes(me, socket, queue))
