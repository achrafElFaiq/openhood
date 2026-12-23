from fastapi import FastAPI

from podcasts.episodes import router as episodes
from podcasts.feeds import router as feeds

app = FastAPI(title="Podcast pipeline")
app.include_router(episodes)
app.include_router(feeds)
