from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from contracts.container import Container
from contracts.db.models import ApiClient
from contracts.db.repository import ContractRepository


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


async def get_session(container: ContainerDep):
    async with container.sessions() as session:
        yield session
        await session.commit()


SessionDep = Annotated[AsyncSession, Depends(get_session)]


async def require_client(x_api_key: Annotated[str, Header()], session: SessionDep, container: ContainerDep) -> str:
    known = await container.redis.get(f"client:{x_api_key}")
    if known:
        return known
    client = await session.scalar(select(ApiClient).where(ApiClient.key == x_api_key))
    if client is None:
        raise HTTPException(401, "unknown client")
    return client.name


def get_contracts(session: SessionDep) -> ContractRepository:
    return ContractRepository(session)


Contracts = Annotated[ContractRepository, Depends(get_contracts)]
