from fastapi import FastAPI
from openhood import openhood
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

app = FastAPI()
part = FastAPI()


def described(watched):
    return [[m.cls.__name__, len(m.args), sorted(m.kwargs)] for m in watched.user_middleware]


@app.get("/middlewares")
def middlewares():
    return described(app)


@part.get("/middlewares")
def part_middlewares():
    return described(part)


@app.get("/last/request")
def last():
    return "last"


app.add_middleware(GZipMiddleware, minimum_size=500)
part.add_middleware(GZipMiddleware)
openhood(app)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["*"])
app.mount("/part", part)


@app.middleware("http")
async def through(request, call_next):
    return await call_next(request)
