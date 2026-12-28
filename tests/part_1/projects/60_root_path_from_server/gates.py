from fastapi import FastAPI
from openhood import openhood
from starlette.middleware.gzip import GZipMiddleware

api = FastAPI(title="Gates")


@api.get("/gates/{gate}")
def gate_state(gate: str):
    return "open"


openhood(api)
app = GZipMiddleware(api)
