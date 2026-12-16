from datetime import date

from fastapi import APIRouter, Depends, HTTPException

from clinic.api.deps import get_appointment_service
from clinic.errors import PatientNotFound, SlotTaken
from clinic.schemas import AppointmentIn
from clinic.services.appointments import AppointmentService

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.get("")
async def day_agenda(day: date, service: AppointmentService = Depends(get_appointment_service)):
    return await service.agenda(day)


@router.post("", status_code=201)
async def book_appointment(body: AppointmentIn, service: AppointmentService = Depends(get_appointment_service)):
    try:
        appointment = await service.book(body.patient_id, body.starts_at, body.reason)
    except PatientNotFound as error:
        raise HTTPException(404, str(error))
    except SlotTaken:
        raise HTTPException(409, "slot already taken")
    return appointment.as_dict()


@router.delete("/{appointment_id}", status_code=204)
async def cancel_appointment(appointment_id: int, service: AppointmentService = Depends(get_appointment_service)):
    if not await service.cancel(appointment_id):
        raise HTTPException(404, "no such appointment")
