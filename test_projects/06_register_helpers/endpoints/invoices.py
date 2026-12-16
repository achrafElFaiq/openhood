from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel

from mailer import Mailer
from store import InvoiceStore


class InvoiceIn(BaseModel):
    customer_id: int
    net: float
    vat_rate: float = 0.2


def with_vat(net: float, rate: float) -> float:
    return round(net * (1 + rate), 2)


def attach(api: FastAPI, store: InvoiceStore, mailer: Mailer, prefix: str = "") -> None:
    @api.post(prefix + "/", status_code=201)
    def create_invoice(body: InvoiceIn, tasks: BackgroundTasks):
        customer = store.get_customer(body.customer_id)
        if not customer:
            raise HTTPException(404, "Unknown customer")
        invoice = store.add_invoice(body.customer_id, with_vat(body.net, body.vat_rate))
        tasks.add_task(mailer.send_invoice, customer["email"], invoice)
        return invoice

    @api.get(f"{prefix}/{{number}}")
    def show_invoice(number: int):
        return store.invoices.get(number)
