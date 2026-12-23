"""The app is created two folders below the project's folder."""
from fastapi import FastAPI
from openhood import openhood

from server.api.v1 import plants, watering

application = FastAPI(title="Greenhouse")
application.include_router(plants.router)
application.include_router(watering.router)
openhood(application)
