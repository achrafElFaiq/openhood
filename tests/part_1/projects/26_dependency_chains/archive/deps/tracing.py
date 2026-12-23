from uuid import uuid4

from fastapi import Request


def _new_id() -> str:
    return uuid4().hex


async def trace_id(request: Request) -> str:
    request.state.trace_id = request.headers.get("x-trace-id") or _new_id()
    return request.state.trace_id
