from fastapi import APIRouter, HTTPException

from delivery.kitchen import Kitchen

router = APIRouter(tags=["orders"])
kitchen = Kitchen()


@router.post("", status_code=201)
async def create_order(restaurant: str, dish: str):
    return kitchen.queue(restaurant, dish)


@router.get("/{order_id}")
async def get_order(order_id: int):
    order = kitchen.get(order_id)
    if order is None:
        raise HTTPException(status_code=404)
    return order


@router.post("/{order_id}/notify")
async def notify_customer(order_id: int, phone: str):
    from delivery.sms import send

    send(phone, f"Order {order_id} is on its way")
    return {"sent": True}
