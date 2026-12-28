from datetime import date, datetime

from clinic.errors import SlotTaken
from clinic.integrations.sms import SmsGateway
from clinic.models import Appointment
from clinic.repositories.appointments import AppointmentRepository
from clinic.services.patients import PatientService


class AppointmentService:
    def __init__(self, appointments: AppointmentRepository, patients: PatientService, sms: SmsGateway):
        self.appointments = appointments
        self.patients = patients
        self.sms = sms

    async def book(self, patient_id: int, starts_at: datetime, reason: str) -> Appointment:
        patient = await self.patients.find(patient_id)
        await self._ensure_free(starts_at)
        appointment = await self.appointments.add(
            Appointment(patient_id=patient.id, starts_at=starts_at, reason=reason)
        )
        await self.sms.confirm(patient.phone, starts_at.isoformat())
        return appointment

    async def agenda(self, day: date) -> dict[int, list[dict]]:
        by_hour: dict[int, list[dict]] = {}
        for appointment in await self.appointments.for_day(day):
            slot = by_hour.get(appointment.starts_at.hour, [])
            slot.append(appointment.as_dict())
            by_hour[appointment.starts_at.hour] = slot
        return by_hour

    async def cancel(self, appointment_id: int) -> bool:
        return await self.appointments.remove(appointment_id) > 0

    async def _ensure_free(self, starts_at: datetime) -> None:
        if await self.appointments.at(starts_at):
            raise SlotTaken(starts_at)
