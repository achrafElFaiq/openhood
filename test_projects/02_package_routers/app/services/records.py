from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import Patient
from ..schemas import PatientCreate


def serialize(patient: Patient) -> dict:
    return {"id": patient.id, "name": patient.name, "email": patient.email}


def all_patients(db: Session) -> list[dict]:
    return [serialize(p) for p in db.scalars(select(Patient).order_by(Patient.name))]


def get_patient(db: Session, patient_id: int) -> dict | None:
    patient = db.get(Patient, patient_id)
    return serialize(patient) if patient else None


def add_patient(db: Session, data: PatientCreate) -> dict:
    patient = Patient(name=data.name, email=data.email)
    db.add(patient)
    db.commit()
    return serialize(patient)
