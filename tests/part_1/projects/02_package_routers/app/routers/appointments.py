from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import AppointmentCreate
from ..services.scheduling import SlotTaken, book, cancel

router = APIRouter()
Db = Annotated[Session, Depends(get_db)]


@router.post("/", status_code=201)
def book_appointment(body: AppointmentCreate, db: Db):
    try:
        return book(db, body)
    except SlotTaken as exc:
        raise HTTPException(409, str(exc))


@router.delete("/{appointment_id}", status_code=204)
def cancel_appointment(appointment_id: int, db: Db):
    cancel(db, appointment_id)
