from contextlib import asynccontextmanager

from fastapi import FastAPI

from contracts.api import contracts as contract_routes
from contracts.api import health, questions
from contracts.config import get_settings
from contracts.container import Container
from contracts.middleware import UsageMiddleware, add_request_id


@asynccontextmanager
async def lifespan(app: FastAPI):
    await app.state.container.redis.ping()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Contract review", lifespan=lifespan)
    app.state.container = Container(get_settings())
    app.add_middleware(UsageMiddleware)
    app.middleware("http")(add_request_id)
    app.include_router(health.router)
    app.include_router(contract_routes.router, prefix="/v1")
    app.include_router(questions.router, prefix="/v1")
    return app
