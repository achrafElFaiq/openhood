"""An app with 300 routes: /route/001 to /route/300."""
from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Many routes")
openhood(app)


def answer():
    return {}


for number in range(1, 301):
    app.get(f"/route/{number:03}")(answer)
