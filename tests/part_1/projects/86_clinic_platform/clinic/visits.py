from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, WebSocket
from pydantic import BaseModel

from clinic.core import Tag, crud, staff

router = APIRouter(prefix="/visits")
nested = APIRouter(prefix="/{item_id}/notes", tags=["notes"])


class Visit(BaseModel):
    patient: int
    at: datetime
    state: Literal["planned", "done"] = "planned"


class Note(BaseModel):
    text: str


@router.get("/today", tags=["agenda"])
def today(doctor: Annotated[list[int] | None, Query()] = None):
    return []


crud(router, Visit, "visits")


@router.post("")
def plan(visit: Visit, who: str = Depends(staff), notify: bool = True) -> Visit:
    return visit


@nested.get("")
def notes(item_id: Annotated[int, Path(ge=1)]) -> list[Note]:
    return []


@nested.post("", status_code=201)
def add_note(item_id: int, note: Note):
    return note


@router.websocket("/live")
async def live(websocket: WebSocket, room: str = "all"):
    """Arrivals in the waiting room."""
    await websocket.accept()


router.include_router(nested, dependencies=[Depends(staff)])
