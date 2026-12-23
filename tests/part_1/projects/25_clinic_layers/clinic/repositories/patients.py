from sqlalchemy.ext.asyncio import AsyncSession

from clinic.models import Patient


class PatientRepository:
    def __init__(self, session: AsyncSession):
        self._session = session

    async def get(self, patient_id: int) -> Patient | None:
        return await self._session.get(Patient, patient_id)

    async def add(self, patient: Patient) -> Patient:
        self._session.add(patient)
        await self._session.commit()
        return patient
