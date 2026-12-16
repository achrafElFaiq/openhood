from fastapi import FastAPI

from payments.correlation import CorrelationIdMiddleware
from payments.routes import router

app = FastAPI(title="Payments")
app.include_router(router, prefix="/v1")


@app.get("/live")
async def live():
    return {"live": True}


app = CorrelationIdMiddleware(app, header="x-correlation-id")
