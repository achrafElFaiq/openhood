from pydantic import BaseModel


class Owner(BaseModel):
    id: int | None = None
    name: str
    phone: str


class Pet(BaseModel):
    id: int | None = None
    name: str
    species: str
    owner_id: int


class Vaccine(BaseModel):
    id: int
    name: str
    months: int
