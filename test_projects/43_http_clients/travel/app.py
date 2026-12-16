from fastapi import FastAPI

from travel.routers import info, trips

app = FastAPI(title="Trip planner")
app.include_router(trips.router, prefix="/trips")
app.include_router(info.router, prefix="/info")
