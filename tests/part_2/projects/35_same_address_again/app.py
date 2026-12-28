from fastapi import FastAPI
from openhood import openhood

app = FastAPI()
openhood(app)


async def wanted():
    return "here"


@app.post("/change/{what}")
async def change(what: str):
    if what == "add":
        app.add_api_route("/wanted", wanted)
    else:
        app.router.routes = [route for route in app.router.routes if getattr(route, "path", "") != "/wanted"]


@app.get("/only-get")
def only_get():
    return "get"


@app.get("/last/request")
def last():
    return "last"
