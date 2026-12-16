from pydantic import BaseModel


class Ticket(BaseModel):
    subject: str
    body: str
    tone: str = "friendly"


class Thread(BaseModel):
    messages: list[str]
