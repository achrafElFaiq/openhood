from fastapi import FastAPI, HTTPException

from store import InvoiceStore


def register_customers(app: FastAPI, store: InvoiceStore) -> None:
    def require_customer(customer_id: int) -> dict:
        customer = store.get_customer(customer_id)
        if not customer:
            raise HTTPException(404)
        return customer

    @app.get("/customers/{customer_id}")
    def show_customer(customer_id: int):
        return require_customer(customer_id)

    @app.put("/customers/{customer_id}")
    def rename_customer(customer_id: int, name: str):
        customer = require_customer(customer_id)
        customer["name"] = name
        return customer
