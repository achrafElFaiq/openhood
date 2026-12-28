import stripe

from box_office.settings import STRIPE_KEY, STRIPE_WEBHOOK_SECRET

stripe.api_key = STRIPE_KEY


def start_payment(order_id: str, cents: int) -> str:
    intent = stripe.PaymentIntent.create(amount=cents, currency="eur", metadata={"order": order_id})
    return intent.client_secret


def refund(payment_id: str) -> None:
    stripe.Refund.create(payment_intent=payment_id)


def read_event(payload: bytes, signature: str):
    return stripe.Webhook.construct_event(payload, signature, STRIPE_WEBHOOK_SECRET)
