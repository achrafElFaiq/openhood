from collections import Counter

from helpdesk.services.tickets import TicketService


class StatsService:
    def __init__(self, tickets: TicketService):
        self.tickets = tickets

    def open_count(self):
        return {"open": len(self.tickets.list_open())}

    def by_team(self):
        return Counter(ticket["team"] for ticket in self.tickets.list_open())

    @staticmethod
    def about():
        return {"service": "helpdesk", "refresh_seconds": 60}
