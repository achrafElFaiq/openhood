from fastapi import Depends, FastAPI

from billing.routers import invoices, quotes
from billing.security import require_api_key

app = FastAPI(title="Billing", version="2.3.0")

app.include_router(invoices.router, prefix="/v1", tags=["v1"], deprecated=True)
app.include_router(invoices.router, prefix="/v2", tags=["v2"], dependencies=[Depends(require_api_key)])
app.include_router(quotes.router, prefix="/v2/quotes", tags=["v2"])
