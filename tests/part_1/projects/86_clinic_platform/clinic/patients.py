from datetime import date
from typing import Annotated

from fastapi import APIRouter, Body, Depends, File, Form, UploadFile, status
from pydantic import BaseModel

from clinic.core import Tag, crud, logged, staff

router = APIRouter(prefix="/patients", tags=[Tag.patients], dependencies=[Depends(staff)])


class Patient(BaseModel):
    name: str
    born: date
    allergies: list[str] = []


@router.get("/search")
async def search(name: str, born_after: date | None = None):
    """Search patients.

    Names are compared without accents."""
    return []


crud(router, Patient, "patients")


@router.post("", status_code=status.HTTP_201_CREATED)
@logged
async def create_patient(patient: Patient) -> Patient:
    """Register a new patient."""
    return patient


@router.patch("/{item_id}")
@logged
async def change_patient(item_id: int, patient: Annotated[dict, Body()], reason: Annotated[str, Body()]):
    return patient


@router.delete("/{item_id}", status_code=204, deprecated=True)
async def forget(item_id: int) -> None:
    """Use the archive instead."""


@router.post("/{item_id}/documents")
async def add_document(item_id: int, document: Annotated[UploadFile, File()], kind: Annotated[str, Form()] = "scan"):
    return document.filename
