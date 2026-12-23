from pydantic import BaseModel


class AlertIn(BaseModel):
    station: str
    level: int
    message: str
