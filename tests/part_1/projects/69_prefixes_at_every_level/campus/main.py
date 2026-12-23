from fastapi import APIRouter, Depends, FastAPI
from openhood import openhood

from campus import guards, rooms

app = FastAPI(title="Campus", dependencies=[Depends(guards.campus_card)])
buildings = APIRouter(prefix="/buildings/{building}")
buildings.include_router(rooms.router)

v1 = APIRouter(prefix="/v1", deprecated=True)
v1.include_router(buildings)
v2 = APIRouter()
v2.include_router(buildings, prefix="/new", tags=["new"], dependencies=[Depends(guards.staff_only)])

app.include_router(v1, prefix="/api")
app.include_router(v2, prefix="/api/v2")
app.include_router(rooms.bookings, prefix="/internal", include_in_schema=False)
openhood(app)
