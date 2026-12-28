from uuid import UUID

from fastapi import FastAPI, Response
from openhood import openhood

app = FastAPI(title="File store", redirect_slashes=False)


@app.api_route("/files/{name:path}", methods=["GET", "HEAD", "PUT"])
def file(name: str):
    return name


@app.head("/quota")
def quota():
    return Response(headers={"x-left": "10"})


@app.options("/quota")
def quota_options():
    return Response(headers={"allow": "HEAD"})


@app.trace("/echo")
def echo():
    return ""


@app.get("/folders")
def folders():
    return "without"


@app.get("/folders/")
def folders_slash():
    return "with"


@app.get("/parts/{number:int}")
def part(number: int):
    return number


@app.get("/ratio/{value:float}")
def ratio(value: float):
    return value


@app.get("/blobs/{blob:uuid}/v{version}.{extension}")
def blob(blob: UUID, version: int, extension: str):
    return extension


@app.get("/status")
def status():
    return 1


@app.get("/status")
def status():  # noqa: F811
    """Never reached: the first one answers."""
    return 2


@app.patch("/tags/{tag}")
@app.post("/tags/{tag}", status_code=201)
@app.delete("/labels/{tag}")
def change_tag(tag: str):
    return tag


openhood(app)
