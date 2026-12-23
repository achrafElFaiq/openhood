from fastapi import FastAPI, Request
from openhood import openhood

app = FastAPI()


@app.api_route("/items/{n}", methods=["GET", "HEAD", "POST"])
async def item(n: int, request: Request):
    body = await request.body()
    return {"n": n, "size": len(body), "version": request.scope["http_version"], "headers": request.headers.items()}


@app.get("/crash/{n}")
def crash(n: int):
    raise RuntimeError("crash")


@app.get("/last/request")
def last():
    return "last"


openhood(app)
