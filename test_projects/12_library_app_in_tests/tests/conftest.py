import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from throttle import MemoryBackend, RateLimit

app = FastAPI()


@app.get("/limited", dependencies=[Depends(RateLimit(2, backend=MemoryBackend()))])
async def limited():
    return {"ok": True}


@pytest.fixture
def client():
    return TestClient(app)
