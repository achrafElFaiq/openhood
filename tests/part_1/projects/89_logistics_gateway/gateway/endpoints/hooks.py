from fastapi import Request

from gateway.registry import endpoint


async def hook(request: Request, source: str):
    """Receive a call of a carrier."""
    return source


for path in ("/hooks/{source}", "/v0/hooks/{source}"):
    endpoint(path, "POST", "PUT", deprecated=path.startswith("/v0"))(hook)
