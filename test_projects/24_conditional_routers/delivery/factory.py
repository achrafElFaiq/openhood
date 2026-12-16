from fastapi import FastAPI

from delivery import settings
from delivery.routers import orders

try:
    from delivery.routers.search import router as search_router
except ImportError:
    from delivery.routers.search_basic import router as search_router


def include_optional(app: FastAPI) -> None:
    if settings.ENABLE_TRACKING:
        from delivery.routers import tracking

        app.include_router(tracking.router)

    if settings.ENABLE_LOYALTY:
        from delivery.routers import loyalty

        app.include_router(loyalty.router, prefix="/loyalty")


def create_app() -> FastAPI:
    app = FastAPI(title="Food delivery")
    app.include_router(orders.router, prefix="/orders")
    app.include_router(search_router, prefix="/restaurants")
    include_optional(app)

    if settings.DEBUG:

        @app.get("/debug/settings")
        def show_settings():
            return {"tracking": settings.ENABLE_TRACKING, "loyalty": settings.ENABLE_LOYALTY}

    return app
