from fastapi import Depends, HTTPException
from pydantic import BaseModel

from helpdesk.roles import RequireRole
from helpdesk.services.tickets import TicketService

from .base import Controller


class NewTicket(BaseModel):
    subject: str
    body: str
    team: str = "support"


class TicketController(Controller):
    prefix = "/tickets"

    def __init__(self, service: TicketService):
        self.service = service
        super().__init__()

    def register(self):
        self.router.add_api_route("", self.index, methods=["GET"])
        self.router.add_api_route("", self.create, methods=["POST"], status_code=201)
        self.router.add_api_route("/{ticket_id}/summary", self.summary, methods=["GET"])
        self.router.add_api_route(
            "/{ticket_id}", self.close, methods=["DELETE"], dependencies=[Depends(RequireRole("agent"))]
        )

    async def index(self, page: int = 1):
        return self.paginate(self.service.list_open(), page)

    async def create(self, ticket: NewTicket):
        return self.service.open(ticket.subject, ticket.body, ticket.team)

    async def summary(self, ticket_id: int):
        return {"summary": await self.service.summarize(self._existing(ticket_id))}

    async def close(self, ticket_id: int):
        self._existing(ticket_id)["open"] = False
        return {"closed": ticket_id}

    def _existing(self, ticket_id: int) -> dict:
        ticket = self.service.get(ticket_id)
        if ticket is None:
            raise HTTPException(status_code=404)
        return ticket
