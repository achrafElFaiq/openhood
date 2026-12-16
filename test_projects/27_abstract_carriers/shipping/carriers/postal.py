from shipping.carriers.remote import RemoteCarrier
from shipping.schemas import Parcel


class PostalCarrier(RemoteCarrier):
    name = "postal"
    url_variable = "POSTAL_URL"

    rates = {"FR": 4.5, "BE": 7.0}

    def quote(self, weight: float, country: str) -> float:
        return self.rates.get(country, 12.0) + weight

    def book(self, parcel: Parcel) -> str:
        return self._call("/labels", parcel.model_dump())["tracking"]
