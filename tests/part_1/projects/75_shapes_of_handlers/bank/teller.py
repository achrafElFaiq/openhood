from fastapi import APIRouter
from pydantic import BaseModel


class Balance(BaseModel):
    """What is left on an account."""

    account: str
    cents: int = 0


class Teller:
    def __init__(self, branch):
        self.branch = branch
        self.router = APIRouter(prefix=f"/{branch}")
        self.router.add_api_route("/queue", self.queue)
        self.router.add_api_route("/close", self.close, methods=["POST"])

    def queue(self, desk: int = 1):
        return desk

    async def close(self):
        """Close the branch."""
        return self.branch

    @classmethod
    def branches(cls, country: str):
        return [country]

    @staticmethod
    def rates():
        """Rates of today."""
        return {}


class NightTeller(Teller):
    async def close(self):
        return "always closed"


class Converter:
    """Converts amounts."""

    def __init__(self, rate):
        self.rate = rate

    def __call__(self, amount: float, currency: str = "EUR"):
        """Convert one amount."""
        return amount * self.rate
