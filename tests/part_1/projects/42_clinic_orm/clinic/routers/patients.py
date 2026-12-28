from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from .. import crud, models, schemas
from ..database import DbSession
from ..services import audit

router = APIRouter(prefix="/patients", tags=["patients"])


def current_patient(patient_id: int, db: DbSession) -> models.Patient:
    patient = crud.get_patient(db, patient_id)
    if patient is None:
        raise HTTPException(404, "patient not found")
    return patient


@router.get("", response_model=list[schemas.PatientOut])
def list_patients(db: DbSession, name: str | None = None, limit: int = 50):
    return crud.patients_named(db, name).limit(limit).all()


@router.post("", response_model=schemas.PatientOut, status_code=201)
def create_patient(data: schemas.PatientIn, db: DbSession, background: BackgroundTasks):
    patient = crud.create_patient(db, data)
    background.add_task(audit.record, f"patient {patient.id} created")
    return patient


@router.get("/{patient_id}", response_model=schemas.PatientOut)
def read_patient(patient: models.Patient = Depends(current_patient)):
    return patient


@router.get("/{patient_id}/history")
def read_history(patient_id: int, db: DbSession):
    patient = crud.get_history(db, patient_id)
    if patient is None:
        raise HTTPException(404)
    return [{"doctor": a.doctor, "starts_at": a.starts_at} for a in patient.appointments]


@router.patch("/{patient_id}", response_model=schemas.PatientOut)
def update_patient(data: schemas.PatientIn, db: DbSession, patient: models.Patient = Depends(current_patient)):
    crud.apply_changes(patient, data)
    db.commit()
    return patient
