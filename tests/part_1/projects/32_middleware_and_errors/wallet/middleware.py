import logging

from fastapi import Request
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from wallet import audit

logger = logging.getLogger("wallet.access")


class RequestLog(BaseHTTPMiddleware):
    def __init__(self, app: ASGIApp, service: str):
        super().__init__(app)
        self.service = service

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        logger.info("%s %s", self._label(request), response.status_code)
        if response.status_code >= 500:
            await run_in_threadpool(audit.send, "server_error", path=request.url.path)
        return response

    def _label(self, request: Request) -> str:
        return f"{self.service} {request.method} {request.url.path}"


class SecurityHeaders:
    def __init__(self, app: ASGIApp, policy: str):
        self.app = app
        self.policy = policy

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message["headers"], *self._headers()]
            await send(message)

        await self.app(scope, receive, send_with_headers)

    def _headers(self) -> list[tuple[bytes, bytes]]:
        return [(b"content-security-policy", self.policy.encode()), (b"x-frame-options", b"DENY")]
