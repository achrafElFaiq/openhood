from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from openhood import openhood

from clinic import __version__, patients, visits
from clinic.core import Tag
from clinic.ops import ops


@asynccontextmanager
async def lifespan(app):
    app.state.ready = True
    yield


app = FastAPI(
    title="Clinic",
    version=__version__,
    summary="Patients and visits",
    lifespan=lifespan,
    openapi_tags=[{"name": "visits", "description": "Planned and past."}, {"name": "patients", "description": "People."}],
)
app.add_middleware(CORSMiddleware, allow_origins=["*"])
openhood(app)
app.include_router(patients.router, prefix="/api")
app.include_router(visits.router, prefix="/api", tags=[Tag.visits])
app.mount("/ops", ops)


@app.get("/version", include_in_schema=False)
def version():
    return __version__


@app.get("/")
async def index():
    return {"name": app.title}
