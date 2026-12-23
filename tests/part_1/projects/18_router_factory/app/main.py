from fastapi import FastAPI

from app.crud import crud_router
from app.repositories import MemoryRepository, PostgresRepository, SqliteRepository
from app.schemas import Owner, Pet, Vaccine

app = FastAPI(title="Vet clinic")

owners = crud_router("owners", Owner, SqliteRepository("owners"))
pets = crud_router("pets", Pet, PostgresRepository("pets"))

app.include_router(owners)
app.include_router(pets)
app.include_router(
    crud_router(
        "vaccines",
        Vaccine,
        MemoryRepository([{"id": 1, "name": "Rabies", "months": 12}]),
        writable=False,
    ),
    prefix="/reference",
)
