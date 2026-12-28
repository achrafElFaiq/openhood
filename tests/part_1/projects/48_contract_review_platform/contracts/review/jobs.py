from contracts.container import Container
from contracts.db.repository import ContractRepository


async def review_contract(container: Container, contract_id: str) -> None:
    async with container.sessions() as session:
        contract = await ContractRepository(session).get(contract_id)
        contract.review = await container.flow.run(contract.document)
        await session.commit()
    if contract.callback_url:
        await container.notifier().send(contract.callback_url, {"contract": contract_id, "status": "reviewed"})
