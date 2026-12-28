"""An app whose code is changed between two starts: a test works on a copy, and removes the route and the function between the marks."""
from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Changing code")
openhood(app)


@app.get("/kept")
def kept():
    return "kept"


# removed: start
def old_price(quantity):
    total = quantity * 3
    return total


@app.get("/gone/{quantity}")
def gone(quantity: int):
    return {"price": old_price(quantity)}
# removed: end
