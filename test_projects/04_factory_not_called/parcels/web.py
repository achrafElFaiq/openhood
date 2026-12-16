import fastapi

from parcels import tracking
from parcels.cache import LabelCache


def build_api():
    api = fastapi.FastAPI(title="Parcel tracking")
    api.state.cache = LabelCache.from_env()
    _add_system_routes(api)
    api.include_router(tracking.router)
    return api


def _add_system_routes(api: fastapi.FastAPI) -> None:
    @api.get("/ping", include_in_schema=False)
    def ping():
        return "pong"
