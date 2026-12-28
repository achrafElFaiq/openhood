from fastapi import APIRouter

from billing.models import InvoiceIn
from billing.tax import add_tax

router = APIRouter()


@router.post("/preview")
async def preview_quote(body: InvoiceIn):
    return {"customer": body.customer, "total": await add_tax(body.amount, body.country)}
