"""What the visitor sends: the app must receive the same bytes, whoever watches."""
import hashlib

from fastapi import FastAPI, File, Form, Request, UploadFile
from openhood import openhood
from pydantic import BaseModel

app = FastAPI()


class Book(BaseModel):
    title: str
    pages: int = 1


@app.post("/raw/{n}")
async def raw(n: int, request: Request):
    body = await request.body()
    return {"size": len(body), "sha": hashlib.sha256(body).hexdigest(), "headers": request.headers.items()}


@app.post("/pieces/{n}")
async def pieces(n: int, request: Request):
    sizes = [len(piece) async for piece in request.stream()]
    return {"size": sum(sizes)}


@app.post("/ignored/{n}")
def ignored(n: int):
    return n


@app.post("/book/{n}")
def book(n: int, book: Book):
    return book


@app.post("/form/{n}")
def form(n: int, title: str = Form()):
    return title


@app.post("/upload/{n}")
def upload(n: int, file: UploadFile = File()):
    return {"name": file.filename, "size": len(file.file.read())}


@app.get("/last/request")
def last():
    return "last"


openhood(app)
