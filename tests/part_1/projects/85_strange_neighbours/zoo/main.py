import math

from fastapi import APIRouter, FastAPI
from openhood import openhood

from zoo.strange import Fallback, NoName, Silent, TimedRoute

app = FastAPI(title="Zoo")
timed = APIRouter(route_class=TimedRoute, prefix="/timed")


@app.get("/animals")
def animals(kind: str = "all"):
    return []


@app.get("/cries", include_in_schema=False)
def cries(kind: str = Silent("roar")):
    return "roar"


@app.get("/sizes", include_in_schema=False)
def sizes(most: float = math.inf, least: float = math.nan):
    return []


@timed.get("/feeding")
def feeding(hour: int):
    return hour


app.include_router(timed)
app.router.routes.append(Fallback())
app.add_api_route("/cages", NoName(), name="cages")
openhood(app)


@app.get("/tickets")
def tickets():
    """Written after the strange ones."""
    return []


Silent.open = True
