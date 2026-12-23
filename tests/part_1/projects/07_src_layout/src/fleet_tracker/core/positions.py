from fleet_tracker.core.geo import distance_km
from fleet_tracker.infra.archive import TripArchive
from fleet_tracker.infra.events import publish


class PositionService:
    def __init__(self, archive: TripArchive):
        self.archive = archive
        self.last: dict[str, tuple[float, float]] = {}

    def record(self, truck: str, lat: float, lon: float) -> float:
        previous = self.last.get(truck, (lat, lon))
        self.last[truck] = (lat, lon)
        moved = distance_km(previous, (lat, lon))
        if moved > 1:
            publish({"truck": truck, "lat": lat, "lon": lon})
        return moved

    def where_is(self, truck: str) -> tuple[float, float] | None:
        return self.last.get(truck)

    def trip(self, truck: str, day: str) -> bytes:
        return self.archive.read(truck, day)
