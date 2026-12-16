from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..database import Appointment
from ..schemas import AppointmentCreate
from .records import get_patient

OPENING_HOURS = {"morning": range(8, 12), "afternoon": range(14, 18)}


class SlotTaken(Exception):
    pass


def is_open(slot: str) -> bool:
    period, _, hour = slot.partition("-")
    return int(hour or 0) in OPENING_HOURS.get(period, ())


def slot_is_free(db: Session, doctor: str, slot: str) -> bool:
    query = select(Appointment).where(Appointment.doctor == doctor, Appointment.slot == slot)
    return db.execute(query).first() is None


def book(db: Session, request: AppointmentCreate) -> dict:
    patient = get_patient(db, request.patient_id)
    if patient is None or not is_open(request.slot) or not slot_is_free(db, request.doctor, request.slot):
        raise SlotTaken(f"{request.slot} is not available")
    appointment = Appointment(patient_id=request.patient_id, doctor=request.doctor, slot=request.slot)
    db.add(appointment)
    db.commit()
    return {"id": appointment.id, "patient": patient["name"], "slot": request.slot}


def cancel(db: Session, appointment_id: int) -> None:
    db.execute(delete(Appointment).where(Appointment.id == appointment_id))
    db.commit()
