from helpdesk.services.summaries import Summarizer


class TicketService:
    def __init__(self, summarizer: Summarizer):
        self.summarizer = summarizer
        self.tickets: dict[int, dict] = {}

    def list_open(self) -> list[dict]:
        return [ticket for ticket in self.tickets.values() if ticket["open"]]

    def get(self, ticket_id: int) -> dict | None:
        return self.tickets.get(ticket_id)

    def open(self, subject: str, body: str, team: str) -> dict:
        ticket = {"id": len(self.tickets) + 1, "subject": subject, "body": body, "team": team, "open": True}
        self.tickets[ticket["id"]] = ticket
        return ticket

    async def summarize(self, ticket: dict) -> str:
        return await self.summarizer.run(f"{ticket['subject']}\n\n{ticket['body']}")
