from fastapi import APIRouter, FastAPI
from openhood import openhood
from pydantic import BaseModel, HttpUrl

from deliveries.document import operation_id, with_logo

app = FastAPI(
    title="Deliveries",
    version="1.9",
    generate_unique_id_function=operation_id,
    servers=[{"url": "https://eu.deliveries.example"}, {"url": "https://us.deliveries.example"}],
)


class Delivery(BaseModel):
    number: str
    weight: float


callbacks = APIRouter()


@callbacks.post("{$callback_url}/delivered")
def delivered(body: Delivery):
    """Sent to the partner."""


@app.post("/deliveries", tags=["deliveries"], callbacks=callbacks.routes, openapi_extra={"x-team": "routing", "x-limits": [1, 2]}, status_code=201)
def create(delivery: Delivery, callback_url: HttpUrl | None = None) -> Delivery:
    return delivery


@app.webhooks.post("delivery-late")
def late(body: Delivery):
    """A partner receives it when a delivery is late."""


@app.get("/deliveries/{number}", tags=["deliveries"], operation_id="read-one", name="one")
def read(number: str) -> Delivery:
    return Delivery(number=number, weight=1)


app.openapi = with_logo(app)
openhood(app)
