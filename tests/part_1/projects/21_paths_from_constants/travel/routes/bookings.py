from fastapi import APIRouter
from pydantic import BaseModel

from travel.services.archive import archive_booking

PREFIX = "/bookings"
CANCEL = "/{reference}/{action}".replace("{action}", "cancel")

router = APIRouter()


class Booking(BaseModel):
    reference: str
    flight_number: str
    passengers: int = 1


@router.post("/")
def create_booking(booking: Booking):
    return {"stored": archive_booking(booking.reference, booking.model_dump_json())}


@router.post(CANCEL)
def cancel_booking(reference: str):
    return {"stored": archive_booking(f"{reference}-cancelled", "{}")}
