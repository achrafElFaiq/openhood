from fastapi import APIRouter

from warehouse.services import shipping

router = APIRouter(prefix="/carriers", tags=["carriers"])


@router.get("/{carrier}/pickups")
async def next_pickups(carrier: str):
    return await shipping.pickups(carrier)
