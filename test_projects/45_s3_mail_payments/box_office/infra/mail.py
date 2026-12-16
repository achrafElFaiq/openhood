import smtplib
from email.message import EmailMessage

from box_office.settings import SMTP_HOST, SMTP_PORT


def compose(to: str, order_id: str, pdf: bytes) -> EmailMessage:
    message = EmailMessage()
    message["To"] = to
    message["From"] = "tickets@box-office.test"
    message["Subject"] = f"Your tickets for order {order_id}"
    message.set_content("See you at the concert.")
    message.add_attachment(pdf, maintype="application", subtype="pdf", filename="ticket.pdf")
    return message


def deliver(message: EmailMessage) -> None:
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.send_message(message)
