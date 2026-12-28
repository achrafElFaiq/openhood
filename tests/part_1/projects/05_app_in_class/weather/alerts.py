from weather.models import AlertIn


class AlertBook:
    def __init__(self):
        self._alerts: list[dict] = []

    def post(self, alert: AlertIn) -> dict:
        entry = {"id": len(self._alerts) + 1, **alert.model_dump()}
        self._alerts.append(entry)
        return entry

    def search(self, station: str | None) -> list[dict]:
        return [a for a in self._alerts if station is None or a["station"] == station]
