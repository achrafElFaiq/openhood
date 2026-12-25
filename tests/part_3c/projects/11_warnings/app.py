"""An app with one function called 6,000 times in a run, more than what is followed."""
from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Warnings")
openhood(app)


def add(total):
    return total + 1


@app.get("/loop")
def loop():
    total = 0
    for _ in range(6_000):
        total = add(total)
    return total


@app.get("/calm")
def calm():
    return {}
