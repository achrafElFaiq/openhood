from typing import TypedDict


class ClaimState(TypedDict, total=False):
    policy_number: str
    text: str
    policy: dict
    amount: float
    cause: str
    covered: bool
    decision: str
    letter: str
