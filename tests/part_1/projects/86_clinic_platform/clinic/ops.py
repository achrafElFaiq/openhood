from fastapi import FastAPI

ops = FastAPI(title="Clinic operations", docs_url=None, redoc_url=None)


@ops.get("/ready")
def ready():
    return True


@ops.post("/cache/{name}/clear")
def clear(name: str, force: bool = False):
    return name
