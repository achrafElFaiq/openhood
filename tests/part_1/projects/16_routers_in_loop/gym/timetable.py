from datetime import date

TIMETABLE = [
    {"id": 1, "name": "Yoga", "weekday": 0, "places": 12},
    {"id": 2, "name": "Boxing", "weekday": 2, "places": 8},
]


def on_day(day: date) -> list[dict]:
    return [c for c in TIMETABLE if c["weekday"] == day.weekday()]


def find(class_id: int) -> dict | None:
    return next((c for c in TIMETABLE if c["id"] == class_id), None)
