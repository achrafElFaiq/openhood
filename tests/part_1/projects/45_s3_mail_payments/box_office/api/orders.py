from uuid import uuid4

from fastapi import APIRouter, Response
from pydantic import BaseModel

from box_office.infra import payments, s3

router = APIRouter()


class NewOrder(BaseModel):
    seats: int
    email: str


@router.post("", status_code=201)
def create_order(order: NewOrder):
    order_id = uuid4().hex
    return {"order": order_id, "client_secret": payments.start_payment(order_id, order.seats * 4500)}


@router.get("/count")
def count_orders():
    return {"paid": s3.count_tickets()}


@router.get("/{order_id}/link")
def ticket_link(order_id: str):
    return {"url": s3.ticket_url(order_id)}


@router.get("/{order_id}/ticket.pdf")
def download_ticket(order_id: str):
    return Response(s3.read_ticket(order_id), media_type="application/pdf")


@router.post("/{payment_id}/refund", status_code=204)
def refund_order(payment_id: str):
    payments.refund(payment_id)
