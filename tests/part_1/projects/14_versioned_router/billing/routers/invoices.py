from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from billing.mailer import send_invoice
from billing.models import Invoice, InvoiceIn
from billing.store import InvoiceStore, get_store
from billing.tax import add_tax

router = APIRouter(prefix="/invoices")

Store = Annotated[InvoiceStore, Depends(get_store)]


@router.get("", response_model=list[Invoice])
async def list_invoices(store: Store):
    return store.all()


@router.post("", response_model=Invoice, status_code=201)
async def create_invoice(body: InvoiceIn, store: Store, tasks: BackgroundTasks):
    total = await add_tax(body.amount, body.country)
    invoice = store.save(Invoice(id=store.next_id(), customer=body.customer, total=total))
    tasks.add_task(send_invoice, invoice)
    return invoice


@router.get("/{invoice_id}", response_model=Invoice)
async def read_invoice(invoice_id: int, store: Store):
    invoice = store.get(invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404)
    return invoice
