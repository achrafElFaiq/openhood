from itertools import count

from shipping.carriers.base import Carrier
from shipping.schemas import Parcel


class StorePickup(Carrier):
    name = "pickup"
    _numbers = count(1)

    def __init__(self, store: str) -> None:
        self.store = store

    def quote(self, weight: float, country: str) -> float:
        return 0.0

    def book(self, parcel: Parcel) -> str:
        return f"{self.store[:3].upper()}-{next(self._numbers)}"

    @classmethod
    def opening_hours(cls) -> dict:
        return {"carrier": cls.name, "hours": cls._hours()}

    @staticmethod
    def _hours() -> list[str]:
        return ["09:00-12:00", "14:00-19:00"]
