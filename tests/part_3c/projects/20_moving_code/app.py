"""An app whose file steps.py is changed between two starts, on a copy: a function is removed, renamed, or calls another one.
The route itself does not change: it calls the functions of a list that are still there."""
import steps
from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Moving code")
openhood(app)


@app.get("/total/{number}")
def total(number: int):
    found = number
    for name in ["extra", "renamed"]:
        step = getattr(steps, name, None)
        if step:
            found = step(found)
    return steps.kept(found)
