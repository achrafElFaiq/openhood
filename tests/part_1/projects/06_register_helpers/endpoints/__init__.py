from .customers import register_customers
from .invoices import attach as attach_invoices
from .system import add_system_routes


def register_all(app, store, mailer):
    add_system_routes(app)
    register_customers(app, store)
    attach_invoices(app, store, mailer, prefix="/invoices")
