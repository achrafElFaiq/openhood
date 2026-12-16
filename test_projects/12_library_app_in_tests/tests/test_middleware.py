from fastapi import FastAPI
from fastapi.testclient import TestClient

from throttle import MemoryBackend, ThrottleMiddleware


def build_app(limit):
    app = FastAPI()
    app.add_middleware(ThrottleMiddleware, backend=MemoryBackend(), limit=limit)

    @app.get("/ping")
    def ping():
        return "pong"

    return app


def test_middleware_blocks_after_limit():
    client = TestClient(build_app(limit=1))
    assert client.get("/ping").status_code == 200
    assert client.get("/ping").status_code == 429
