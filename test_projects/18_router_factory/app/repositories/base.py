from abc import ABC, abstractmethod


class Repository(ABC):
    @abstractmethod
    def list(self) -> list[dict]: ...

    @abstractmethod
    def get(self, item_id: int) -> dict | None: ...

    @abstractmethod
    def insert(self, values: dict) -> int: ...

    def create(self, values: dict) -> dict:
        values.pop("id", None)
        return {**values, "id": self.insert(values)}
