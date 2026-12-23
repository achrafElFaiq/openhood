from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/plants", tags=["plants"])
PLANTS = {1: "fern", 2: "cactus"}


@router.get("/{plant_id}")
def get_plant(plant_id: int):
    if plant_id not in PLANTS:
        raise HTTPException(404)
    return PLANTS[plant_id]
