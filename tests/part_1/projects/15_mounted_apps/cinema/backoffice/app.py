from fastapi import Depends, FastAPI

from cinema.backoffice import reports
from cinema.backoffice.access import require_staff
from cinema.backoffice.planning import Planning

backoffice = FastAPI(title="Cinema back office", dependencies=[Depends(require_staff)])
planning = Planning()


@backoffice.post("/screenings", status_code=201)
def plan_screening(movie_id: int, room: str):
    return planning.add(movie_id, room)


@backoffice.delete("/screenings/{screening_id}", status_code=204)
def cancel_screening(screening_id: int):
    planning.delete(screening_id)


backoffice.mount("/reports", reports.api)
