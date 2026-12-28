import smtplib
from email.message import EmailMessage

from billing.models import Invoice


def render(invoice: Invoice) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = f"Invoice {invoice.id}"
    message["From"] = "billing@example.test"
    message["To"] = invoice.customer
    message.set_content(f"Amount due: {invoice.total}")
    return message


def send_invoice(invoice: Invoice) -> None:
    with smtplib.SMTP("mail.example.test", 587) as smtp:
        smtp.send_message(render(invoice))
