import hashlib

from redis.asyncio import Redis


class AnswerCache:
    def __init__(self, redis: Redis):
        self.redis = redis

    def _key(self, contract_id: str, question: str) -> str:
        return f"answer:{contract_id}:{hashlib.sha256(question.encode()).hexdigest()}"

    async def get(self, contract_id: str, question: str) -> str | None:
        return await self.redis.get(self._key(contract_id, question))

    async def put(self, contract_id: str, question: str, answer: str) -> None:
        await self.redis.setex(self._key(contract_id, question), 3600, answer)
