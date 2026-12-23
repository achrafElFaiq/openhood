from pydantic import BaseModel


class PatientCreate(BaseModel):
    name: str
    email: str


class AppointmentCreate(BaseModel):
    patient_id: int
    doctor: str
    slot: str
