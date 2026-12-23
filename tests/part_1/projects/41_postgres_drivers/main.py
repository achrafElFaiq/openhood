from fastapi import FastAPI

from depot.lifespan import lifespan
from depot.routers import drivers, parcels, reports

app = FastAPI(title="Parcel depot", lifespan=lifespan)
app.include_router(parcels.router, prefix="/parcels")
app.include_router(drivers.router, prefix="/drivers")
app.include_router(reports.router, prefix="/reports")
