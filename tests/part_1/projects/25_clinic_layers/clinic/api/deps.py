import os

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from clinic.db import get_session
from clinic.integrations.sms import SmsGateway
from clinic.repositories.appointments import AppointmentRepository
from clinic.repositories.patients import PatientRepository
from clinic.services.appointments import AppointmentService
from clinic.services.patients import PatientService


def get_sms() -> SmsGateway:
    return SmsGateway(os.getenv("SMS_URL", "http://sms.test"))


def get_patient_service(
    session: AsyncSession = Depends(get_session), sms: SmsGateway = Depends(get_sms)
) -> PatientService:
    return PatientService(PatientRepository(session), sms)


def get_appointment_service(
    session: AsyncSession = Depends(get_session),
    patients: PatientService = Depends(get_patient_service),
    sms: SmsGateway = Depends(get_sms),
) -> AppointmentService:
    return AppointmentService(AppointmentRepository(session), patients, sms)
