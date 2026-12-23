from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from fleet_tracker.api.dependencies import Positions

router = APIRouter(prefix="/trucks", tags=["trucks"])


class Position(BaseModel):
    lat: float
    lon: float


@router.post("/{truck}/position")
def report_position(truck: str, position: Position, positions: Positions):
    return {"moved_km": positions.record(truck, position.lat, position.lon)}


@router.get("/{truck}/position")
def last_position(truck: str, positions: Positions):
    found = positions.where_is(truck)
    if found is None:
        raise HTTPException(status_code=404)
    return {"lat": found[0], "lon": found[1]}


@router.get("/{truck}/trips/{day}")
def download_trip(truck: str, day: str, positions: Positions):
    return Response(positions.trip(truck, day), media_type="application/geo+json")
