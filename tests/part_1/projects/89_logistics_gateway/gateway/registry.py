"""Every endpoint is declared in a table, then added in one place."""
from dataclasses import dataclass, field
from typing import Any, Callable

ENDPOINTS: list["Endpoint"] = []


@dataclass
class Endpoint:
    path: str
    function: Callable[..., Any]
    methods: tuple[str, ...] = ("GET",)
    options: dict[str, Any] = field(default_factory=dict)


def endpoint(path, *methods, **options):
    def register(function):
        ENDPOINTS.append(Endpoint(path, function, methods or ("GET",), options))
        return function

    return register
