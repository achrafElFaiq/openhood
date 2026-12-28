from abc import ABC, abstractmethod

from fastapi import APIRouter

from assistant.schemas import ChatRequest


class Agent(ABC):
    name: str

    def router(self) -> APIRouter:
        router = APIRouter(prefix=f"/{self.name}", tags=["agents"])
        router.post("/run", name=f"run {self.name}")(self.run)
        router.get("/card")(self.card)
        return router

    def card(self):
        """What the agent can do."""
        return {"name": self.name}

    @abstractmethod
    async def run(self, request: ChatRequest): ...
