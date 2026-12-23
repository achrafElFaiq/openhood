import os

from fastapi import FastAPI

from travel.core.config import settings
from travel.core.paths import API_PREFIX, Section
from travel.routes import bookings, flights, hotels

METRICS_PATH = os.getenv("METRICS_PATH", "/internal/metrics")

app = FastAPI(title=settings.project_name)

app.include_router(flights.router, prefix=API_PREFIX)
app.include_router(hotels.router, prefix=f"{API_PREFIX}/{Section.HOTELS.value}")
app.include_router(bookings.router, prefix=settings.partner_prefix + bookings.PREFIX)


@app.get(METRICS_PATH)
def metrics():
    return {"searches": flights.searches.get("total", 0)}


@app.get(settings.health_path)
def health():
    return {"status": "ok"}
