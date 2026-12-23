from fastapi import Depends, FastAPI, WebSocket
from openhood import openhood

from game import live


async def region(region: str = "eu"):
    return region


app = FastAPI(title="Card game", dependencies=[Depends(region)])
app.include_router(live.router, prefix="/v1")


@app.websocket_route("/raw/{room}")
async def raw(websocket):
    """Without FastAPI."""
    await websocket.accept()


@app.websocket("/echo")
async def echo(websocket: WebSocket):
    await websocket.accept()


@app.get("/echo", include_in_schema=False)
def echo_help(verbose: bool = False):
    """How to use the echo."""
    return "Use a WebSocket."


@app.get("/scores", deprecated=True, tags=["scores"])
def scores(top: int = 10):
    return []


@app.get("/scores/{player}", include_in_schema=False, deprecated=True, tags=["scores"], summary="One player")
def player_score(player: str):
    return 0


openhood(app)
