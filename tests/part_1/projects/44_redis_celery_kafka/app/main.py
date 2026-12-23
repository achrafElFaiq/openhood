from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import events
from app.routes import jobs, videos


@asynccontextmanager
async def lifespan(app: FastAPI):
    await events.start()
    yield
    await events.stop()


app = FastAPI(title="Video platform", lifespan=lifespan)
app.include_router(videos.router)
app.include_router(jobs.router)
