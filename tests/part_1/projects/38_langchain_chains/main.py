from fastapi import FastAPI

from screening.routes import router

app = FastAPI(title="Recruiting screening")
app.include_router(router, prefix="/api")
