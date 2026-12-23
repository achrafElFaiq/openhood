from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import chat_router, history_router
from .assistant import Assistant
from .history import ConversationLog
from .settings import Settings, get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    app.state.assistant = Assistant(settings.openai_api_key, settings.chat_model)
    app.state.log = ConversationLog()
    yield
    await app.state.assistant.close()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Helpdesk assistant", lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(CORSMiddleware, allow_origins=["*"])
    app.include_router(chat_router, prefix="/api")
    app.include_router(history_router, prefix="/api")

    @app.get("/healthz")
    async def healthz():
        return {"model": settings.chat_model}

    return app
