from fastapi import HTTPException

from .deps.auth import CurrentUser


class QuotaBook:
    def __init__(self, allowed: int):
        self.allowed = allowed
        self.used: dict[str, int] = {}

    async def reserve(self, user: CurrentUser) -> int:
        left = self.allowed - self.used.get(user.name, 0)
        if left <= 0:
            raise HTTPException(429, "quota used up")
        self.used[user.name] = self.used.get(user.name, 0) + 1
        return left - 1

    def reset(self) -> None:
        self.used.clear()


quota = QuotaBook(allowed=100)
