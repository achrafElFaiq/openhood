from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete

from ..database import DbSession
from ..models import Appointment
from ..schemas import AppointmentIn
from ..services.scheduling import Scheduler, SlotTaken

router = APIRouter(prefix="/appointments", tags=["appointments"])


def get_scheduler(db: DbSession) -> Scheduler:
    return Scheduler(db)


@router.post("", status_code=201)
def book(data: AppointmentIn, scheduler: Scheduler = Depends(get_scheduler)):
    try:
        return {"id": scheduler.book(data).id}
    except SlotTaken:
        raise HTTPException(409, "slot taken")


@router.delete("/{appointment_id}", status_code=204)
def cancel(appointment_id: int, db: DbSession):
    db.execute(delete(Appointment).where(Appointment.id == appointment_id))
    db.commit()
