from datetime import date

from fastapi import APIRouter

from gym import timetable

router = APIRouter()


@router.get("/{day}")
def classes_of_day(day: date):
    return timetable.on_day(day)
