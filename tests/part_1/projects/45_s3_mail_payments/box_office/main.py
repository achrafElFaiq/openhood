from fastapi import FastAPI

from box_office.api.orders import router as orders_router
from box_office.api.posters import router as posters_router
from box_office.api.webhooks import stripe_webhook

app = FastAPI(title="Concert box office")
app.include_router(orders_router, prefix="/orders", tags=["orders"])
app.include_router(posters_router, prefix="/posters", tags=["posters"])
app.add_api_route("/webhooks/stripe", stripe_webhook, methods=["POST"])
