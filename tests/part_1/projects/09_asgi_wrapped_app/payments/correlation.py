from contextvars import ContextVar
from uuid import uuid4

correlation_id: ContextVar[str] = ContextVar("correlation_id", default="")


def current_correlation_id() -> str:
    return correlation_id.get()


class CorrelationIdMiddleware:
    def __init__(self, app, header: str):
        self.app = app
        self.header = header.encode()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = self.read_header(scope) or uuid4().hex
        correlation_id.set(request_id)

        async def send_with_header(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), (self.header, request_id.encode())]
            await send(message)

        await self.app(scope, receive, send_with_header)

    def read_header(self, scope) -> str | None:
        value = dict(scope["headers"]).get(self.header)
        return value.decode() if value else None
