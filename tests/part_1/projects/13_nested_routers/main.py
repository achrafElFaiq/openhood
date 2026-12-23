from fastapi import FastAPI

from warehouse.api import api

app = FastAPI(title="Warehouse Control")
app.include_router(api, prefix="/api")


@app.get("/health")
def health():
    return {"status": "up"}
