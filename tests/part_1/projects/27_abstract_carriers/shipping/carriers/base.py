import logging
from abc import ABC, abstractmethod

from shipping.schemas import Parcel

logger = logging.getLogger(__name__)


class Carrier(ABC):
    name: str = "carrier"
    max_weight: float = 30

    @abstractmethod
    def quote(self, weight: float, country: str) -> float: ...

    @abstractmethod
    def book(self, parcel: Parcel) -> str:
        """Return the tracking number."""

    def validate(self, parcel: Parcel) -> None:
        if parcel.weight > self.max_weight:
            raise ValueError(f"{self.name} accepts up to {self.max_weight} kg")

    def ship(self, parcel: Parcel) -> dict:
        self.validate(parcel)
        price = self.quote(parcel.weight, parcel.country)
        tracking = self.book(parcel)
        self.after_booking(tracking)
        return {"carrier": self.name, "tracking": tracking, "price": price}

    def after_booking(self, tracking: str) -> None:
        logger.info("booked %s", tracking)
