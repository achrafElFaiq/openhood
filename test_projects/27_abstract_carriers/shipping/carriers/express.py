from shipping.carriers.remote import RemoteCarrier
from shipping.schemas import Parcel


class ExpressCarrier(RemoteCarrier):
    name = "express"
    url_variable = "EXPRESS_URL"
    max_weight = 70

    def __init__(self) -> None:
        super().__init__()
        self.session.headers["X-Account"] = "demo"

    def validate(self, parcel: Parcel) -> None:
        super().validate(parcel)
        if not self._served(parcel.country):
            raise ValueError(f"express does not deliver to {parcel.country}")

    def quote(self, weight: float, country: str) -> float:
        return self._call("/rates", {"weight": weight, "country": country})["amount"]

    def book(self, parcel: Parcel) -> str:
        return self._call("/bookings", parcel.model_dump())["id"]

    def after_booking(self, tracking: str) -> None:
        self.session.put(f"{self.base_url}/bookings/{tracking}/priority", json={"level": 1}, timeout=10)

    def _served(self, country: str) -> bool:
        return country in {"FR", "DE", "ES"}
