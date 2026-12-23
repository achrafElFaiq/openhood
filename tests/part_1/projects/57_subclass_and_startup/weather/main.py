from contextlib import asynccontextmanager

from openhood import openhood

from weather import stations
from weather.base import ServiceApp


@asynccontextmanager
async def lifespan(app):
    for name in stations.load():
        app.add_api_route(f"/stations/{name}", stations.reader(name), name=name, tags=["stations"])
    app.include_router(stations.router, prefix="/admin")
    yield
    stations.closed = True


app = ServiceApp("Weather", lifespan=lifespan)
openhood(app)


@app.get("/forecast")
def forecast(days: int = 3):
    return ["sun"] * days
