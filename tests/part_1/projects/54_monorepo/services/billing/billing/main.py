from fastapi import FastAPI
from openhood import openhood

from billing.invoices import router

app = FastAPI(title="Billing")
app.include_router(router)
openhood(app)
