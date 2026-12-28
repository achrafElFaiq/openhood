from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from contracts.db.models import Contract


class ContractRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, contract_id: str) -> Contract | None:
        return await self.session.get(Contract, contract_id)

    async def latest(self, limit: int) -> list[Contract]:
        result = await self.session.execute(select(Contract).order_by(Contract.id.desc()).limit(limit))
        return self._unpack(result)

    def add(self, contract: Contract) -> None:
        self.session.add(contract)

    async def save(self) -> None:
        await self.session.commit()

    @staticmethod
    def _unpack(result) -> list[Contract]:
        return list(result.scalars().all())
