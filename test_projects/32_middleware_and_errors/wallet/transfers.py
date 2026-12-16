from fastapi import APIRouter
from pydantic import BaseModel

from wallet.audit import mask, send
from wallet.errors import InsufficientFunds
from wallet.store import balance_of, change, check_open

router = APIRouter(prefix="/transfers")


class Transfer(BaseModel):
    source: str
    target: str
    amount: int


def ensure_funds(account_id: str, amount: int) -> None:
    balance = balance_of(account_id)
    if balance < amount:
        raise InsufficientFunds(balance, amount)


@router.post("")
def transfer(order: Transfer):
    check_open(order.source)
    ensure_funds(order.source, order.amount)
    change(order.source, -order.amount)
    change(order.target, order.amount)
    send("transfer", source=mask(order.source), target=mask(order.target), amount=order.amount)
    return {"status": "done"}
