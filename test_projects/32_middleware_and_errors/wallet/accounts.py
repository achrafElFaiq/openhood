from fastapi import APIRouter

from wallet import store

router = APIRouter(prefix="/accounts")


@router.put("/{account_id}", status_code=201)
def open_account(account_id: str):
    store.open_account(account_id)
    return {"id": account_id, "balance": 0}


@router.get("/{account_id}")
def read_account(account_id: str):
    return {"id": account_id, "balance": store.balance_of(account_id)}


@router.post("/{account_id}/deposits")
def deposit(account_id: str, amount: int):
    store.check_open(account_id)
    store.change(account_id, amount)
    return {"deposited": amount}
