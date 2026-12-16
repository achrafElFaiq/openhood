import asyncio

from fastapi import WebSocket, WebSocketDisconnect

from station.readings import average


async def follow(websocket: WebSocket, sensor: str):
    await websocket.accept()
    try:
        while True:
            await websocket.send_json(await average(sensor))
            await asyncio.sleep(5)
    except WebSocketDisconnect:
        return
