from shipping.carriers.base import Carrier
from shipping.carriers.express import ExpressCarrier
from shipping.carriers.pickup import StorePickup
from shipping.carriers.postal import PostalCarrier

_CARRIERS: dict[str, type[Carrier]] = {
    "postal": PostalCarrier,
    "express": ExpressCarrier,
}


def get_carrier(code: str) -> Carrier:
    if code == "pickup":
        return StorePickup(store="Paris")
    return _CARRIERS[code]()
