from fastapi import APIRouter, WebSocket

sync_router = APIRouter()


def search(q: str):
    return []


def export(format: str = "md"):
    """The notebook as a file."""
    return ""


@sync_router.websocket("/live")
async def live(websocket: WebSocket):
    await websocket.accept()


@sync_router.post("/now")
def sync_now(force: bool = False):
    return force
