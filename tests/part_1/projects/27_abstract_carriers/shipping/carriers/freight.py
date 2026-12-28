from shipping.carriers.remote import RemoteCarrier
from shipping.schemas import Parcel


class FreightCarrier(RemoteCarrier):
    name = "freight"
    url_variable = "FREIGHT_URL"
    max_weight = 900

    def quote(self, weight: float, country: str) -> float:
        return max(80.0, weight * 0.6)

    def book(self, parcel: Parcel) -> str:
        return self._call("/pallets", {"to": parcel.recipient, "kg": parcel.weight})["reference"]
