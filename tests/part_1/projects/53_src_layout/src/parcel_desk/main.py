from fastapi import FastAPI
from openhood import openhood

from .lockers import router

app = FastAPI(title="Parcel desk", summary="Lockers of one station", description="Used by couriers.")
app.include_router(router, prefix="/lockers", tags=["lockers"])
openhood(app)
