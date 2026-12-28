from collections import defaultdict

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.rooms: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, room: str, websocket: WebSocket):
        await websocket.accept()
        self.rooms[room].add(websocket)

    def disconnect(self, room: str, websocket: WebSocket):
        self.rooms[room].discard(websocket)

    async def broadcast(self, room: str, payload: dict):
        for websocket in list(self.rooms[room]):
            await websocket.send_json(payload)


manager = ConnectionManager()
