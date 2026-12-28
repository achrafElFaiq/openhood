"""Exception handlers are called by the framework: nobody of the project."""
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from openhood import openhood
from truth import options, ran

app = FastAPI()
openhood(app, **options(__file__))


class ShopClosed(Exception):
    pass


def leaf(caller):
    return ran("leaf", caller)


@app.exception_handler(ShopClosed)
async def on_closed(request: Request, error: ShopClosed):
    me = ran("on_closed", request.url.path.rpartition("/")[2])
    return JSONResponse([str(error), leaf(me)], 503)


@app.exception_handler(HTTPException)
def on_http_error(request: Request, error: HTTPException):
    me = ran("on_http_error", request.url.path.rpartition("/")[2])
    return JSONResponse([error.detail, leaf(me)], error.status_code)


@app.exception_handler(RequestValidationError)
async def on_bad_request(request: Request, error: RequestValidationError):
    me = ran("on_bad_request", request.url.path.rpartition("/")[2])
    return JSONResponse([len(error.errors()), leaf(me)], 422)


@app.exception_handler(Exception)
async def on_anything(request: Request, error: Exception):
    me = ran("on_anything", request.url.path.rpartition("/")[2])
    return JSONResponse([str(error), leaf(me)], 500)


def broken(caller, error):
    ran("broken", caller, fails=True)
    raise error


@app.get("/of_the_project/{name}")
async def of_the_project(name: str):
    broken(ran("of_the_project", name, fails=True), ShopClosed("planned"))


@app.get("/of_the_framework/{name}")
def of_the_framework(name: str):
    broken(ran("of_the_framework", name, fails=True), HTTPException(409, "planned"))


@app.get("/bad_request/{name}")
async def bad_request(name: str, number: int):
    ran("bad_request", name)


@app.get("/anything/{name}")
async def anything(name: str):
    broken(ran("anything", name, fails=True), RuntimeError("planned"))
