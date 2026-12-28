from fastapi import FastAPI
from openhood import openhood
from shop_common.health import router as health

app = FastAPI(title="Orders")
app.include_router(health)


@app.get("/orders/{number}")
def get_order(number: str):
    return {"number": number}


openhood(app)
