from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    phone: Mapped[str]

    def as_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "phone": self.phone}


class Appointment(Base):
    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"))
    starts_at: Mapped[datetime]
    reason: Mapped[str]

    def as_dict(self) -> dict:
        return {"id": self.id, "patient_id": self.patient_id, "starts_at": self.starts_at.isoformat(), "reason": self.reason}
