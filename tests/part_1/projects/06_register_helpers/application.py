from fastapi import FastAPI as Api

from endpoints import register_all
from mailer import Mailer
from store import InvoiceStore

service = Api(title="Invoicing")
register_all(service, InvoiceStore(), Mailer("smtp.invoices.test"))
