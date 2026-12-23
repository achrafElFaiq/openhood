from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from ..models import Appointment
from ..schemas import AppointmentIn


class SlotTaken(Exception):
    pass


class Scheduler:
    def __init__(self, db: Session):
        self.db = db

    def is_free(self, doctor: str, starts_at) -> bool:
        taken = select(exists().where(Appointment.doctor == doctor, Appointment.starts_at == starts_at))
        return not self.db.scalar(taken)

    def book(self, data: AppointmentIn) -> Appointment:
        if not self.is_free(data.doctor, data.starts_at):
            raise SlotTaken(data.doctor)
        appointment = self._stage(data)
        self.db.commit()
        return appointment

    def _stage(self, data: AppointmentIn) -> Appointment:
        appointment = Appointment(**data.model_dump())
        self.db.add(appointment)
        return appointment
