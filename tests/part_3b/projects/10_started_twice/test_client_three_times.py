"""`with TestClient(app)` three times: requests 0 to 29."""
from app import app
from fastapi.testclient import TestClient

for time in range(3):
    with TestClient(app) as client:
        for n in range(10):
            assert client.get(f"/add/{time * 10 + n}").json() == time * 10 + n + 1
