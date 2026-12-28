from fastapi import APIRouter, FastAPI
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from openhood import openhood
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

app = FastAPI()
shop = FastAPI()
old = Starlette(routes=[Route("/things/{n:int}", lambda request: JSONResponse(request.path_params["n"]))])
inside_old = FastAPI()
small = FastAPI()
late = FastAPI()
loose = APIRouter()
anywhere = FastAPI()


@app.get("/last/request")
def last():
    return "last"


@app.get("/shop/first/{n}")
def before_the_mount(n: int):
    return "main app"


@shop.get("/")
def shop_home():
    return "shop"


@shop.get("/items/{n}")
def item(n: int):
    return n


@inside_old.get("/items/{n}")
def old_item(n: int):
    return n


@loose.get("/items/{n}")
def loose_item(n: int):
    return n


@small.get("/items/{n}")
def small_item(n: int):
    return n


@late.get("/items/{n}")
def late_item(n: int):
    return n


@anywhere.get("/anywhere/{n}")
def anywhere_item(n: int):
    return n


@shop.get("/first/{n}")
def hidden_by_main(n: int):
    return "shop"


@shop.middleware("http")
async def closed(request, call_next):
    if "x-closed" in request.headers:
        return PlainTextResponse("closed", 503)
    return await call_next(request)


async def plain(scope, receive, send):
    await PlainTextResponse("plain")(scope, receive, send)


old.router.routes.append(Mount("/deeper/{level}", app=inside_old))
app.mount("/shop", shop)
app.mount("/old", old)
app.mount("/loose", loose)
app.mount("/plain", plain)
app.mount("/static", StaticFiles(directory="files"))
app.router.routes.append(Mount("/small", app=small, middleware=[Middleware(GZipMiddleware)]))
openhood(app)
app.mount("/late", late)
app.mount("", anywhere)
