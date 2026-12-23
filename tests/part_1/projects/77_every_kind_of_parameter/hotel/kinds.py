from datetime import date, datetime, time, timedelta
from decimal import Decimal
from enum import Enum, IntEnum
from typing import NewType


class Board(str, Enum):
    none = "none"
    half = "half"


class Stars(IntEnum):
    one = 1
    five = 5


type RoomNumber = int
GuestId = NewType("GuestId", int)
__all__ = ["Board", "Stars", "RoomNumber", "GuestId", "date", "datetime", "time", "timedelta", "Decimal"]
