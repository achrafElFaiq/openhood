from datetime import datetime

from pydantic import BaseModel


class PatientIn(BaseModel):
    name: str
    phone: str


class AppointmentIn(BaseModel):
    patient_id: int
    starts_at: datetime
    reason: str = "consultation"
