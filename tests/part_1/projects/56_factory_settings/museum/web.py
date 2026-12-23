from fastapi import APIRouter, FastAPI
from openhood import openhood

from museum.settings import Settings


def register_rooms(app: FastAPI, settings: Settings):
    @app.get("/rooms/{room}")
    def show_room(room: int, floor: int = settings.release[0]):
        return {"room": room, "floor": floor}


def build_tickets() -> APIRouter:
    router = APIRouter(prefix="/tickets")

    @router.post("")
    async def sell(count: int = 1):
        return {"sold": count}

    return router


def create_app() -> FastAPI:
    settings = Settings()
    app = FastAPI(
        title=f"Museum of {settings.city}",
        version=".".join(map(str, settings.release)),
        description=f"Rooms{' and tickets' if settings.tickets else ''}.",
    )
    register_rooms(app, settings)
    if settings.tickets:
        app.include_router(build_tickets(), tags=["tickets"])
    if settings.debug:

        @app.get("/debug")
        def debug():
            return vars(settings)

    openhood(app)
    return app
