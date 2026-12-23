from itertools import count


class Occupancy:
    def __init__(self, places: int):
        self.places = places
        self.parked: dict[int, str] = {}
        self._numbers = count(1)

    def free(self) -> int:
        return self.places - len(self.parked)

    def enter(self, plate: str) -> int | None:
        if self.free() < 1:
            return None
        number = next(self._numbers)
        self.parked[number] = plate
        return number

    def get(self, number: int) -> str | None:
        return self.parked.get(number)
