class Mailbox:
    def __init__(self) -> None:
        self.sent: list[dict] = []

    def send_message(self, to: str, subject: str) -> None:
        self.sent.append({"to": to, "subject": subject})


smtp = Mailbox()
