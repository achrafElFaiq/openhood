from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from bank.decorators import audited, feature, retry
from bank.ledger import ledger
from bank.network import settle

router = APIRouter(tags=["transfers"])


class Transfer(BaseModel):
    source: str
    target: str
    amount: int


def check_funds(transfer: Transfer) -> None:
    if ledger.balance(transfer.source) < transfer.amount:
        raise HTTPException(status_code=409, detail="Insufficient funds")


@router.post("", status_code=201)
@router.put("/{key}")
@audited("transfer")
async def transfer_money(transfer: Transfer, key: str | None = None):
    check_funds(transfer)
    reference = await settle(transfer.target, transfer.amount)
    ledger.post(transfer.source, transfer.target, transfer.amount)
    return {"reference": reference, "key": key}


@router.post("/simulate")
@feature("simulation")
@audited(action="simulation")
@retry(2)
async def simulate(transfer: Transfer):
    check_funds(transfer)
    return {"accepted": True}
