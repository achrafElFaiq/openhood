"""Middlewares that send a request to another route than the one its address or method says."""
from fastapi import FastAPI
from openhood import openhood

app = FastAPI()


class Rewrite:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            headers = dict(scope["headers"])
            if scope["path"].startswith("/old/"):  # changes the request it was given
                scope["path"] = scope["path"].replace("/old/", "/new/")
                scope["raw_path"] = scope["path"].encode()
            elif scope["path"].startswith("/ancient/"):  # passes a changed copy
                path = scope["path"].replace("/ancient/", "/new/")
                scope = {**scope, "path": path, "raw_path": path.encode()}
            if b"x-http-method-override" in headers:
                scope = {**scope, "method": headers[b"x-http-method-override"].decode()}
        await self.app(scope, receive, send)


@app.get("/new/{n}")
def new(n: int):
    return n


@app.delete("/new/{n}")
def remove(n: int):
    return -n


@app.get("/last/request")
def last():
    return "last"


app.add_middleware(Rewrite)
openhood(app)
