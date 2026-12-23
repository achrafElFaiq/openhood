import asyncio

from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from openhood import openhood


class OwnError(Exception):
    pass


class BadHandler(Exception):
    pass


def closed():
    raise HTTPException(423, "closed")


def cleanup():
    yield 1
    raise RuntimeError("while cleaning up")


app = FastAPI()
area = APIRouter(prefix="/area", dependencies=[Depends(closed)])


@app.exception_handler(OwnError)
async def own_error(request, error):
    return JSONResponse({"own": True}, 409)


@app.exception_handler(BadHandler)
async def bad_handler(request, error):
    raise RuntimeError("the handler crashes too")


@app.exception_handler(404)
async def not_found(request, error):
    return JSONResponse({"nothing": "here"}, 200)


@app.exception_handler(RequestValidationError)
async def invalid(request, error):
    return JSONResponse({"invalid": True}, 400)


@app.exception_handler(Exception)
async def crashed(request, error):
    return JSONResponse({"sorry": True}, 500)


@app.get("/books/{n}")
def book(n: int):
    return n


@app.get("/secret/{n}")
def secret(n: int, token=Depends(HTTPBearer())):
    return n


@area.get("/{n}")
def inside(n: int):
    return n


@app.get("/teapot/{n}")
def teapot(n: int):
    raise HTTPException(418)


@app.get("/own-error/{n}")
def raises_own_error(n: int):
    raise OwnError


@app.get("/crash/{n}")
def crash(n: int):
    raise RuntimeError("crash")


@app.get("/not-found/{n}")
def raises_not_found(n: int):
    raise HTTPException(404)


@app.get("/handler-crash/{n}")
def handler_crash(n: int):
    raise BadHandler


@app.get("/cleanup-crash/{n}")
def cleanup_crash(n: int, value=Depends(cleanup)):
    return n


@app.get("/group/{n}")
async def group(n: int):
    raise ExceptionGroup("several", [ValueError("a"), KeyError("b")])


@app.get("/says-405/{n}")
def says_405(n: int):
    raise HTTPException(405)


@app.get("/cancelled/{n}")
async def cancelled(n: int):
    raise asyncio.CancelledError


@app.get("/last/request")
def last():
    return "last"


app.include_router(area)
openhood(app)
