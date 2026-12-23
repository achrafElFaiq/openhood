from fastapi import FastAPI, Request, Response
from openhood import openhood

app = FastAPI()


@app.api_route("/all/{n}", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE", "QUERY", "PURGE", "PROPFIND"])
async def everything(n: int, request: Request):
    return Response(request.method + str(n))


@app.get("/read/{n}")
def read(n: int):
    return n


@app.head("/read/{n}")
def look(n: int):
    return Response(headers={"x-number": str(n)})


@app.post("/read/{n}")
def write(n: int):
    return n


@app.get("/only-get/{n}")
def only_get(n: int):
    return n


@app.get("/last/request")
def last():
    return "last"


openhood(app)
