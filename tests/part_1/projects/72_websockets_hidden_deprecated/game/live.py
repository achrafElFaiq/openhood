from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, Query, WebSocket

router = APIRouter(prefix="/live", tags=["live"])


async def player(websocket: WebSocket, session: Annotated[str | None, Cookie()] = None, token: str | None = None):
    return session or token


@router.websocket("/tables/{table}")
async def table_events(
    websocket: WebSocket,
    table: int,
    player: Annotated[str, Depends(player)],
    speed: Annotated[float, Query(gt=0)] = 1.0,
    user_agent: Annotated[str | None, Header()] = None,
):
    """Every move of a table."""
    await websocket.accept()


@router.websocket("/lobby")
async def lobby(ws: WebSocket):
    await ws.accept()
