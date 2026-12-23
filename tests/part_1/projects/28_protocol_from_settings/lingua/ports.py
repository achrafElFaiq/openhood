from typing import Protocol


class Translator(Protocol):
    async def translate(self, text: str, target: str) -> str: ...


class Store(Protocol):
    def save(self, key: str, text: str) -> None: ...

    def load(self, key: str) -> str | None: ...
