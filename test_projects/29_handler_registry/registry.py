import inspect
from collections.abc import Callable
from typing import Any

EVENTS: dict[str, Callable[[dict], Any]] = {}


def register(*types: str):
    def decorator(function: Callable[[dict], Any]):
        for type_ in types:
            EVENTS[type_] = function
        return function

    return decorator


async def dispatch(type_: str, data: dict) -> Any:
    result = EVENTS[type_](data)
    if inspect.isawaitable(result):
        result = await result
    return result
