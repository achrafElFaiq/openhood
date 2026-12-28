from typing import Any, List, Optional, Union

from fastapi import APIRouter, Cookie, Header, Path, Query

from hotel.kinds import Board, Stars, date

router = APIRouter(prefix="/old", tags=["old"])


@router.get("/rooms/{room}")
def room(
    room: int = Path(..., ge=1, description="Number on the door"),
    night: date = Query(...),
    board: Board = Board.half,
    stars: Stars = Query(Stars.five),
    q: Optional[str] = None,
    words: List[str] = Query([]),
    sizes: Optional[List[int]] = Query(None, alias="size"),
    price: Union[int, float] = Query(10.5, gt=0),
    x_request_id: str = Header("none"),
    user_agent: Optional[str] = Header(None),
    strange_header: str = Header("a", convert_underscores=False),
    lang: str = Header("fr", alias="Accept-Language"),
    session: Optional[str] = Cookie(None),
    theme: str = Cookie("dark", alias="ui-theme"),
    empty: str = "",
    anything: Any = None,
    untyped=3,
):
    return room
