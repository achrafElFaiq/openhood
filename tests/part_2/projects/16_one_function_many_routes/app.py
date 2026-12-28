from fastapi import APIRouter, FastAPI, Request, WebSocket
from fastapi.responses import PlainTextResponse
from openhood import openhood

app = FastAPI()
shop = FastAPI()
books = APIRouter(prefix="/books")


@app.get("/a/{n}")
@app.api_route("/b/{n}", methods=["GET", "POST"])
def number(n: int):
    return n


@app.get("/old/c/{n}")
@app.get("/c/{n}")
def end_of_the_other(n: int):
    """One path is the end of the other."""
    return n


@app.get("/d/{n}")
@shop.get("/d/{n}")
def in_two_apps(n: int):
    return n


@books.get("/{n}")
def book(n: int):
    return n


@shop.get("/items/{n}")
def item(n: int):
    return n


@app.websocket("/live/{n}")
@app.websocket("/old-live/{n}")
async def live(websocket: WebSocket, n: int):
    await websocket.accept()


app.include_router(books, prefix="/v1")
app.include_router(books, prefix="/v2")
app.mount("/shop", shop)
app.mount("/cities/{city}/shop", shop)


@app.middleware("http")
async def refuse(request: Request, call_next):
    if "x-refuse" in request.headers:
        return PlainTextResponse("no", 401)
    return await call_next(request)


@app.get("/last/request")
def last():
    return "last"


openhood(app)
