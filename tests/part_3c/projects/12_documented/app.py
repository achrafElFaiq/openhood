"""An app with a rich documentation: tags in an order, summaries, deprecated and hidden routes, a route of a
library, models that hold each other, and a long list of models."""
from typing import Literal

from fastapi import APIRouter, FastAPI
from fastapi.openapi.docs import get_swagger_ui_oauth2_redirect_html as page_of_a_library
from openhood import openhood
from pydantic import BaseModel, Field, create_model

TAGS = [
    {"name": "zoo", "description": "Animals and their cages."},
    {"name": "admin", "description": "For <b>staff</b> only."},
]
app = FastAPI(title="Documented", openapi_tags=TAGS)
openhood(app)


class Cage(BaseModel):
    width: int = Field(description="In metres.")


class Animal(BaseModel):
    """One animal of the zoo."""

    name: str
    cage: Cage
    children: list["Animal"] = []
    kind: Literal["cat", "bird"] = "cat"


@app.get("/unsorted")
def no_tag_at_all():
    return {}


@app.get("/admin/stats", tags=["admin"], summary="Figures of the day")
def stats():
    return {}


@app.get("/animals", tags=["zoo"], response_model=list[Animal])
def list_animals():
    """Every animal we have.

    Second paragraph with details.
    """
    return []


@app.post("/animals", tags=["zoo", "admin"], status_code=201, response_model=Animal,
          responses={409: {"description": "This animal is already here"}})
def add_animal(animal: Animal):
    return animal


@app.get("/animals/old", tags=["zoo"], deprecated=True, summary="Do not use")
def old_animals():
    return {}


@app.get("/secret", tags=["zoo"], include_in_schema=False)
def secret_door():
    return {"open": True}


app.get("/from-a-library", tags=["admin"])(page_of_a_library)

Wide = create_model("Wide", **{f"field_{number:03}": (int, ...) for number in range(1, 121)})


@app.get("/wide", tags=["admin"], response_model=Wide)
def wide():
    return {}


many = APIRouter(prefix="/many", tags=["many models"])
for number in range(1, 41):
    model = create_model(f"Model{number:02}", value=(int, ...))
    many.add_api_route(f"/{number:02}", lambda: {}, response_model=model, name=f"many_{number:02}")
app.include_router(many)
