import asyncio
from fastapi import FastAPI, Body, Query, HTTPException
from pydantic import BaseModel
from openhood import openhood

app = FastAPI(openapi_tags=[{"name": "Fruit", "description": "Fresh picks"}])


class Basket(BaseModel):
    fruit: str


def decorate(word):
    return word + "!"


def alternate():
    return "extra"


@app.post("/pick/{slot}", tags=["Fruit"], summary="Choose produce",
          description="Select a `fruit`.", response_model=Basket)
async def pick(slot: int, basket: Basket = Body(example={"fruit": "pear"}),
               double: bool = Query(False, description="Repeat selection")):
    label = decorate(basket.fruit)
    if double:
        label += alternate()
    return Basket(fruit=decorate(label))


@app.get("/slow")
async def slow():
    await asyncio.sleep(6)
    return "done"


@app.get("/conflict", deprecated=True)
async def conflict():
    raise HTTPException(409, "occupied")


@app.get("/unused")
async def unused():
    return "idle"


openhood(app, port=19211)
