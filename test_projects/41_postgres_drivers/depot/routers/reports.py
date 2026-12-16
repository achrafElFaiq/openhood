from fastapi import APIRouter, BackgroundTasks

from depot.repositories.totals import daily_totals, refresh_totals

router = APIRouter()


@router.get("/daily")
def daily(day: str):
    return daily_totals(day)


@router.post("/refresh", status_code=202)
async def refresh(background: BackgroundTasks):
    background.add_task(refresh_totals)
    return {"status": "started"}
