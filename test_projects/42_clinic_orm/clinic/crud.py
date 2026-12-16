from sqlalchemy import select
from sqlalchemy.orm import Query, Session, selectinload

from . import models, schemas


def get_patient(db: Session, patient_id: int) -> models.Patient | None:
    return db.get(models.Patient, patient_id)


def get_history(db: Session, patient_id: int) -> models.Patient | None:
    statement = (
        select(models.Patient)
        .where(models.Patient.id == patient_id)
        .options(selectinload(models.Patient.appointments))
    )
    return db.scalars(statement).one_or_none()


def patients_named(db: Session, name: str | None) -> Query:
    query = db.query(models.Patient).order_by(models.Patient.name)
    if name:
        query = query.filter(models.Patient.name.ilike(f"%{name}%"))
    return query


def create_patient(db: Session, data: schemas.PatientIn) -> models.Patient:
    patient = models.Patient(**data.model_dump())
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient


def apply_changes(patient: models.Patient, data: schemas.PatientIn) -> None:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(patient, field, value)
