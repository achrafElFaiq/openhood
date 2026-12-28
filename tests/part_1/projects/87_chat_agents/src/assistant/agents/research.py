from assistant.agents.base import Agent
from assistant.schemas import ChatRequest


class Research(Agent):
    name = "research"

    async def run(self, request: ChatRequest, depth: int = 2):
        """Search, then write."""
        return depth


class Code(Agent):
    name = "code"

    async def run(self, request: ChatRequest):
        return {}
