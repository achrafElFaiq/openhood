from pydantic import BaseModel


class Parcel(BaseModel):
    recipient: str
    country: str = "FR"
    weight: float
