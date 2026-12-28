from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Reading room", version="2.1.0")
openhood(app)

from reading_room import desks  # noqa: E402

SEATS = {"a1": "free", "a2": "taken"}


@app.get("/seats")
def list_seats(only_free: bool = False):
    """Every seat of the room."""
    return [s for s, state in SEATS.items() if not only_free or state == "free"]


@app.delete("/seats/{seat}", status_code=204)
async def release_seat(seat: str) -> None:
    SEATS[seat] = "free"


app.include_router(desks.router, prefix="/desks")
