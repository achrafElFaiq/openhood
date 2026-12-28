from fastapi import APIRouter, Depends

from campus.guards import language

router = APIRouter(prefix="/rooms", tags=["rooms"], dependencies=[Depends(language)])
bookings = APIRouter(prefix="/{room_id}/bookings", tags=["bookings"])


@router.get("")
def list_rooms():
    return []


@bookings.get("/{day:path}", tags=["calendar"])
def bookings_of_day(room_id: int, day: str):
    return []


@bookings.post("", deprecated=True)
def book(room_id: int):
    return room_id


router.include_router(bookings, tags=["nested"])


@router.get("/{room_id}")
def one_room(room_id: int):
    """Added after the bookings were included."""
    return room_id
