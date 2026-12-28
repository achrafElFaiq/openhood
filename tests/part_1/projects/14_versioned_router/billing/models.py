from pydantic import BaseModel


class InvoiceIn(BaseModel):
    customer: str
    amount: float
    country: str = "FR"


class Invoice(BaseModel):
    id: int
    customer: str
    total: float
