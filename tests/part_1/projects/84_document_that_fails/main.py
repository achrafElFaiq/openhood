from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Tides")


@app.get("/tides/{port}")
def tides(port: str):
    return []


def openapi_from_file():
    return Path("exported_openapi.yaml").read_text()


app.openapi = openapi_from_file
openhood(app)
