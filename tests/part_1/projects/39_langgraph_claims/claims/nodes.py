from pydantic import BaseModel

from claims.llm import complete, model
from claims.policies import find_policy
from claims.state import ClaimState


class Facts(BaseModel):
    amount: float
    cause: str


extractor = model.with_structured_output(Facts)


def load_policy(state: ClaimState) -> dict:
    return {"policy": find_policy(state["policy_number"])}


async def extract_facts(state: ClaimState) -> dict:
    facts = await extractor.ainvoke(f"Extract the amount and the cause:\n{state['text']}")
    return {"amount": facts.amount, "cause": facts.cause}


def check_cover(state: ClaimState) -> dict:
    policy = state["policy"]
    covered = state["cause"] in policy["causes"] and state["amount"] <= policy["limit"]
    return {"covered": covered, "decision": "accepted" if covered else "refused"}


def next_step(state: ClaimState) -> str:
    return "done" if state["covered"] else "write"


class LetterWriter:
    def __init__(self, signature: str):
        self.signature = signature

    async def __call__(self, state: ClaimState) -> dict:
        body = await complete(f"Explain politely why the claim is refused: {state['cause']}")
        return {"letter": self._sign(body)}

    def _sign(self, body: str) -> str:
        return f"{body}\n\n{self.signature}"
