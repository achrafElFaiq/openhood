from fastapi import APIRouter

router = APIRouter(tags=["loyalty"])

POINTS = {"ana": 120}


@router.get("/{customer}")
async def points(customer: str):
    return {"points": POINTS.get(customer, 0)}
