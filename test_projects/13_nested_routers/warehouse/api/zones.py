from fastapi import APIRouter

from warehouse.services.layout import layout

from .bins import router as bins_router

router = APIRouter(prefix="/zones", tags=["zones"])


@router.get("/")
def list_zones(site_id: str):
    return layout.zones(site_id)


router.include_router(bins_router, prefix="/{zone_id}/bins")
