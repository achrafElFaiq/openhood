from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PatientIn(BaseModel):
    name: str
    phone: str | None = None


class PatientOut(PatientIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class AppointmentIn(BaseModel):
    patient_id: int
    doctor: str
    starts_at: datetime
