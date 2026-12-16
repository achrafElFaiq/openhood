from fastapi import APIRouter

from bank.decorators import feature, timed
from bank.ledger import ledger

router = APIRouter(tags=["accounts"])


@router.get("/accounts/{iban}")
@router.get("/v1/accounts/{iban}", deprecated=True)
@timed
def account(iban: str):
    return {"iban": iban, "balance": ledger.balance(iban)}


@router.get("/accounts/{iban}/overdraft")
@feature("overdraft")
def overdraft(iban: str):
    return {"allowed": ledger.balance(iban) > 1000}
