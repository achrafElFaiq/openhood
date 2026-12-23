from fastapi import APIRouter

from delivery.geo import courier_position, distance_km

router = APIRouter(prefix="/tracking", tags=["tracking"])


@router.get("/{courier_id}")
async def track(courier_id: str, lat: float, lon: float):
    position = await courier_position(courier_id)
    return {"distance_km": distance_km(position, (lat, lon))}
