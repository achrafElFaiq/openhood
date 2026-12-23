import smtplib
from email.message import EmailMessage


class Mailer:
    def __init__(self, host: str):
        self.host = host

    def compose(self, to: str, invoice: dict) -> EmailMessage:
        message = EmailMessage()
        message["To"], message["From"] = to, "invoices@company.test"
        message["Subject"] = f"Invoice {invoice['number']}"
        message.set_content(f"Amount due: {invoice['total']}")
        return message

    def send_invoice(self, to: str, invoice: dict) -> None:
        with smtplib.SMTP(self.host) as smtp:
            smtp.send_message(self.compose(to, invoice))
