from fastapi import APIRouter

from cinema.seating import SeatMap

router = APIRouter()


@router.get("/{screening_id}/seats")
def free_seats(screening_id: int):
    return {"free": SeatMap(screening_id).free()}


@router.put("/{screening_id}/seats/{seat}")
def hold_seat(screening_id: int, seat: str):
    return {"held": SeatMap(screening_id).hold(seat)}
