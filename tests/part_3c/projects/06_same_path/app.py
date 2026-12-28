"""One path with two methods, each with its own function, and one path for every method that changes something."""
from fastapi import FastAPI, HTTPException
from openhood import openhood

app = FastAPI(title="Same path")
openhood(app)


@app.get("/baskets")
def read_basket():
    return {}


@app.post("/baskets")
def fill_basket():
    raise HTTPException(409, "already full")


@app.put("/basket")
def replace_basket():
    return {}


@app.patch("/basket")
def change_basket():
    return {}


@app.delete("/basket")
def empty_basket():
    return {}
