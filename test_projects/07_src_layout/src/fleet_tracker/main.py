from fastapi import FastAPI

from fleet_tracker.api.trucks import router as trucks_router
from fleet_tracker.core import distance_km

app = FastAPI(title="Fleet tracker")
app.include_router(trucks_router)


@app.get("/distance")
def distance(lat1: float, lon1: float, lat2: float, lon2: float):
    return {"km": distance_km((lat1, lon1), (lat2, lon2))}
