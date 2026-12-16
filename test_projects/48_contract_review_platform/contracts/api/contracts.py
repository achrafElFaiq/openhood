from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile

from contracts.db.models import Contract
from contracts.dependencies import ContainerDep, Contracts, require_client
from contracts.review.jobs import review_contract

router = APIRouter(prefix="/contracts", dependencies=[Depends(require_client)])


@router.post("", status_code=202)
async def upload_contract(
    file: UploadFile,
    contracts: Contracts,
    container: ContainerDep,
    background: BackgroundTasks,
    callback_url: Annotated[str | None, Form()] = None,
):
    contract_id = uuid4().hex
    key = f"{contract_id}/{file.filename}"
    await container.documents.save(key, await file.read())
    contracts.add(Contract(id=contract_id, title=file.filename, document=key, callback_url=callback_url))
    await contracts.save()
    background.add_task(review_contract, container, contract_id)
    return {"id": contract_id}


@router.get("")
async def list_contracts(contracts: Contracts, limit: int = 20):
    return [{"id": c.id, "title": c.title} for c in await contracts.latest(limit)]


@router.get("/{contract_id}")
async def read_contract(contract_id: str, contracts: Contracts, container: ContainerDep):
    contract = await contracts.get(contract_id)
    if contract is None:
        raise HTTPException(404)
    return {"title": contract.title, "review": contract.review, "file": container.documents.link(contract.document)}
