from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from fleet_tracker.core import PositionService
from fleet_tracker.infra.archive import TripArchive


@lru_cache(maxsize=1)
def position_service() -> PositionService:
    return PositionService(TripArchive("fleet-trips"))


Positions = Annotated[PositionService, Depends(position_service)]
