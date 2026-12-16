from fastapi import APIRouter, Depends, HTTPException, Request

from parking.occupancy import Occupancy

router = APIRouter(tags=["tickets"])


def occupancy(request: Request) -> Occupancy:
    return request.app.occupancy


@router.post("", status_code=201)
def take_ticket(plate: str, parked: Occupancy = Depends(occupancy)):
    number = parked.enter(plate)
    if number is None:
        raise HTTPException(409, "car park full")
    return {"ticket": number}


@router.get("/{number}")
def read_ticket(number: int, parked: Occupancy = Depends(occupancy)):
    plate = parked.get(number)
    if plate is None:
        raise HTTPException(404)
    return {"ticket": number, "plate": plate}
