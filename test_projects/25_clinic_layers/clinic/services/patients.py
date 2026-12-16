from clinic.errors import PatientNotFound
from clinic.integrations.sms import SmsGateway
from clinic.models import Patient
from clinic.repositories.patients import PatientRepository


class PatientService:
    def __init__(self, patients: PatientRepository, sms: SmsGateway):
        self.patients = patients
        self.sms = sms

    async def register(self, name: str, phone: str) -> Patient:
        patient = await self.patients.add(Patient(name=name, phone=self._normalise(phone)))
        await self.sms.welcome(patient.phone)
        return patient

    async def find(self, patient_id: int) -> Patient:
        patient = await self.patients.get(patient_id)
        if patient is None:
            raise PatientNotFound(patient_id)
        return patient

    @staticmethod
    def _normalise(phone: str) -> str:
        return phone.replace(" ", "")
