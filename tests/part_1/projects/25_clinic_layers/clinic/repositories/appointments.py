from datetime import date, datetime, time

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from clinic.models import Appointment


class AppointmentRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def for_day(self, day: date) -> list[Appointment]:
        query = select(Appointment).where(
            Appointment.starts_at.between(datetime.combine(day, time.min), datetime.combine(day, time.max))
        )
        return list(await self._session.scalars(query))

    async def at(self, starts_at: datetime) -> Appointment | None:
        return await self._session.scalar(select(Appointment).where(Appointment.starts_at == starts_at))

    async def add(self, appointment: Appointment) -> Appointment:
        self._session.add(appointment)
        await self._session.commit()
        return appointment

    async def remove(self, appointment_id: int) -> int:
        result = await self._session.execute(delete(Appointment).where(Appointment.id == appointment_id))
        await self._session.commit()
        return result.rowcount

    async def for_patient(self, patient_id: int) -> list[Appointment]:
        return list(await self._session.scalars(select(Appointment).where(Appointment.patient_id == patient_id)))
