class InvoiceStore:
    def __init__(self):
        self.customers = {1: {"name": "Acme", "email": "billing@acme.test"}}
        self.invoices = {}

    def get_customer(self, customer_id: int) -> dict | None:
        return self.customers.get(customer_id)

    def add_invoice(self, customer_id: int, total: float) -> dict:
        number = len(self.invoices) + 1
        self.invoices[number] = {"number": number, "customer_id": customer_id, "total": total}
        return self.invoices[number]
