from fastapi import APIRouter

from server.hardware import valves

router = APIRouter(prefix="/watering", tags=["watering"])
router.add_api_route("/open", valves.open_valve, methods=["POST"])


@router.get("/next")
async def next_round(zone: str = "all"):
    return {"zone": zone, "in_minutes": 30}
