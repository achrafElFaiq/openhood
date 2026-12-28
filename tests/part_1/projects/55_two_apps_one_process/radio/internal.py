from fastapi import FastAPI
from openhood import openhood

internal = FastAPI(title="Radio studio", version="4")
openhood(internal)


@internal.get("/status")
def status(studio: int):
    return {"studio": studio}


@internal.post("/skip")
def skip():
    return "skipped"
