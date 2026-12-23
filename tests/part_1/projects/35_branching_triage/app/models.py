from pydantic import BaseModel


class Ticket(BaseModel):
    id: int
    customer: str
    text: str

    def is_empty(self) -> bool:
        return not self.text.strip()


class Reply(BaseModel):
    status: str
    message: str = ""
