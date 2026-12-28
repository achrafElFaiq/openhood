from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from payments import gateway
from payments.ledger import ledger

router = APIRouter(prefix="/payments")


class PaymentRequest(BaseModel):
    amount: int
    currency: str = "EUR"
    card_token: str


@router.post("")
async def pay(body: PaymentRequest):
    result = await gateway.charge(body.amount, body.currency, body.card_token)
    ledger.post(result["id"], body.amount)
    return {"id": result["id"]}


@router.get("/{charge_id}")
async def read_payment(charge_id: str):
    return ledger.get(charge_id)


@router.post("/{charge_id}/refund")
async def refund_payment(charge_id: str):
    if ledger.get(charge_id) is None:
        raise HTTPException(404)
    await gateway.refund(charge_id)
    ledger.mark_refunded(charge_id)
    return ledger.get(charge_id)
