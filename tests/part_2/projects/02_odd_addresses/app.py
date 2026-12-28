from fastapi import FastAPI
from openhood import openhood

app = FastAPI()


@app.get("/items/{name}")
def item(name: str, q: str = ""):
    return {"name": name, "q": q}


@app.get("/files/{name:path}")
def file(name: str):
    return {"file": name}


@app.get("/café/{n}")
def coffee(n: int):
    return n


@app.get("/two words/{n}")
def two_words(n: int):
    return n


@app.get("/v{major}.{minor}/{n}")
def versions(major: int, minor: int, n: int):
    return [major, minor, n]


@app.get("/")
def home():
    return "home"


@app.get("/last/request")
def last():
    return "last"


openhood(app)
