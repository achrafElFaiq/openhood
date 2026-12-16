from fastapi import APIRouter, HTTPException

from warehouse.services.layout import layout

from . import zones

router = APIRouter(tags=["sites"])


@router.get("")
def list_sites():
    return layout.sites()


@router.get("/{site_id}")
def get_site(site_id: str):
    site = layout.site(site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Unknown site")
    return site


router.include_router(zones.router, prefix="/{site_id}")
