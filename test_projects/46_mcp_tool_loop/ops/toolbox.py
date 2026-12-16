from collections.abc import Callable
from datetime import datetime, timezone


class Toolbox:
    def __init__(self) -> None:
        self._tools: dict[str, Callable[..., str]] = {}

    def tool(self, fn: Callable[..., str]) -> Callable[..., str]:
        self._tools[fn.__name__] = fn
        return fn

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def list_tools(self) -> list[str]:
        return sorted(self._tools)

    def call_tool(self, name: str, arguments: dict) -> str:
        return self._tools[name](**arguments)


toolbox = Toolbox()


@toolbox.tool
def current_time() -> str:
    return datetime.now(timezone.utc).isoformat()


@toolbox.tool
def severity(errors_per_minute: int) -> str:
    return "critical" if errors_per_minute > 100 else "minor"
