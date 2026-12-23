import os
from functools import partial

from fastapi import APIRouter, FastAPI
from openhood import openhood

from sensors import kinds
from sensors.generated import dew_point

app = FastAPI(title="Sensors")

for kind in ("wind", "rain"):
    router = APIRouter(prefix=f"/{kind}", tags=[kind])
    router.get("/{sensor}")(kinds.make_reader(kind))
    router.add_api_route("/threshold", partial(kinds.set_threshold, kind), methods=["PUT"], name=f"threshold-{kind}")
    app.include_router(router)

forgotten = APIRouter(prefix="/forgotten")


@forgotten.get("/values")
def forgotten_values():
    return []


if os.environ.get("SENSORS_ALERTS") == "yes":

    @app.get("/alerts")
    def alerts():
        return []

else:

    @app.get("/alerts")
    def alerts_off():
        return "off"


if os.environ.get("SENSORS_LAB"):

    @app.get("/lab")
    def lab():
        return "lab"


app.get("/dew-point")(dew_point)
app.add_api_route("/version", lambda: "1", methods=["GET"], name="version")
openhood(app)
