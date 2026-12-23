from club.bus import producer
from club.ledger import charge
from club.mailbox import smtp


@producer.subscribe("loan.created")
def confirm_loan(payload: dict) -> None:
    smtp.send_message(payload["member"], f"Loan {payload['id']} is ready")


@producer.subscribe("loan.created")
def charge_deposit(payload: dict) -> None:
    charge(payload["member"], 500)
