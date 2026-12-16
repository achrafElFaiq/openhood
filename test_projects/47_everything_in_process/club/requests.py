from dataclasses import dataclass
from itertools import count


@dataclass
class LoanRequest:
    id: int
    game_id: int
    member: str
    status: str = "open"


_requests: dict[int, LoanRequest] = {}
_ids = count(1)


def post(game_id: int, member: str) -> LoanRequest:
    request = LoanRequest(next(_ids), game_id, member)
    _requests[request.id] = request
    return request


def get(request_id: int) -> LoanRequest | None:
    return _requests.get(request_id)
