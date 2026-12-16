from billing.models import Invoice


class InvoiceStore:
    def __init__(self) -> None:
        self.rows: dict[int, Invoice] = {}

    def all(self) -> list[Invoice]:
        return list(self.rows.values())

    def get(self, invoice_id: int) -> Invoice | None:
        return self.rows.get(invoice_id)

    def next_id(self) -> int:
        return len(self.rows) + 1

    def save(self, invoice: Invoice) -> Invoice:
        self.rows[invoice.id] = invoice
        return invoice


_store = InvoiceStore()


def get_store() -> InvoiceStore:
    return _store
