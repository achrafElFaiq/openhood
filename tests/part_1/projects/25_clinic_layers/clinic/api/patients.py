from fastapi import APIRouter, Depends, HTTPException

from clinic.api.deps import get_patient_service
from clinic.errors import PatientNotFound
from clinic.schemas import PatientIn
from clinic.services.patients import PatientService

router = APIRouter(prefix="/patients", tags=["patients"])


@router.post("", status_code=201)
async def create_patient(body: PatientIn, service: PatientService = Depends(get_patient_service)):
    patient = await service.register(body.name, body.phone)
    return patient.as_dict()


@router.get("/{patient_id}")
async def read_patient(patient_id: int, service: PatientService = Depends(get_patient_service)):
    try:
        patient = await service.find(patient_id)
    except PatientNotFound as error:
        raise HTTPException(404, str(error))
    return patient.as_dict()
