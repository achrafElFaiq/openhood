"""An app whose OpenAPI document can not be made. Its routes still work."""
from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Broken document")
openhood(app)


def no_document():
    raise RuntimeError("the document is <b>broken</b>")


app.openapi = no_document


@app.get("/hello/{name}")
def hello(name: str, times: int = 1):
    return f"hello {name} " * times
