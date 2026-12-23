import random
from typing import Annotated, Literal

from fastapi import APIRouter, Cookie, Header, Path, Query
from pydantic import AfterValidator

from hotel.kinds import Board, Decimal, GuestId, RoomNumber, datetime, time, timedelta

router = APIRouter(prefix="/new", tags=["new"])
Limit = Annotated[int, Query(le=100, description="How many")]


def even(value: int) -> int:
    return value - value % 2


@router.get("/rooms/{room}/{floor}")
def room(
    room: Annotated[int, Path(title="Room", ge=1)],
    floor: RoomNumber,
    since: datetime,
    guest: GuestId,
    sort: Literal["price", "size"] = "price",
    level: Literal[1, 2] | None = None,
    limit: Limit = 20,
    pair: Annotated[int, AfterValidator(even)] = 4,
    made: Annotated[list[str], Query(min_length=1)] = ["a"],
    tags: Annotated[set[str] | None, Query(alias="tag")] = None,
    at: time | None = None,
    stay: timedelta = timedelta(days=1),
    budget: Decimal = Decimal("99.90"),
    secret: Annotated[str, Query(include_in_schema=False)] = "no",
    old: Annotated[bool, Query(deprecated=True)] = False,
    words: Annotated[str | None, Query(validation_alias="search-words")] = None,
    x_trace: Annotated[list[str] | None, Header()] = None,
    if_match: Annotated[str, Header()] = "*",
    visit: Annotated[int, Cookie()] = 0,
):
    return room


@router.get("/random")
def lucky(seed: int = Query(default_factory=lambda: random.randint(0, 9)), boards: list[Board] = Query(default=[Board.none])):
    return seed
