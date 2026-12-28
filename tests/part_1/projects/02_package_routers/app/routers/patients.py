from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import PatientCreate
from ..services import records

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("")
def list_patients(db: Session = Depends(get_db)):
    return records.all_patients(db)


@router.post("", status_code=201)
def create_patient(body: PatientCreate, db: Session = Depends(get_db)):
    return records.add_patient(db, body)


@router.get("/{patient_id}")
def read_patient(patient_id: int, db: Session = Depends(get_db)):
    patient = records.get_patient(db, patient_id)
    if patient is None:
        raise HTTPException(404, "Unknown patient")
    return patient
