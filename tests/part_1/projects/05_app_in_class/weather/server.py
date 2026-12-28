from fastapi import FastAPI, HTTPException

from weather.alerts import AlertBook
from weather.models import AlertIn
from weather.provider import ForecastProvider, ProviderError


class WeatherServer:
    def __init__(self, region: str):
        self.region = region
        self.provider = ForecastProvider()
        self.alerts = AlertBook()
        self.app = FastAPI(title=f"Weather {region}")
        self._setup_routes()

    def _setup_routes(self) -> None:
        self.app.add_api_route("/forecast/{station}", self.forecast, methods=["GET"])
        self.app.add_api_route("/alerts", self.list_alerts)
        self.app.add_api_route("/alerts", self.create_alert, methods=["POST"], status_code=201)

        @self.app.get("/about")
        async def about():
            return {"region": self.region, "source": self.provider.describe()}

    async def forecast(self, station: str, days: int = 3):
        try:
            hours = await self.provider.hourly(station, days)
        except ProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc))
        return {"station": station, "max": self._peak(hours), "hours": hours}

    async def list_alerts(self, station: str | None = None):
        return self.alerts.search(station)

    async def create_alert(self, alert: AlertIn):
        return self.alerts.post(alert)

    @staticmethod
    def _peak(hours: list[float]) -> float | None:
        return max(hours, default=None)
