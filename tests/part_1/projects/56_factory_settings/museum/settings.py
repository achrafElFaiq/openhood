import os
from dataclasses import dataclass, field


@dataclass
class Settings:
    city: str = field(default_factory=lambda: os.environ.get("MUSEUM_CITY", "Nowhere"))
    release: tuple = (4, 2)
    tickets: bool = field(default_factory=lambda: os.environ.get("MUSEUM_TICKETS") == "on")
    debug: bool = field(default_factory=lambda: os.environ.get("MUSEUM_DEBUG") == "on")
