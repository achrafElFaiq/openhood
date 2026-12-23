from fastapi import FastAPI

from src.assistant.api import api_router

app = FastAPI(title="Assistant")
app.include_router(api_router, prefix="/api")
