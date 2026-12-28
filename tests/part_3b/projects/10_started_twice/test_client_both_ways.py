"""Without lifespan, then with it, then without again. Requests 0 to 29."""
from app import app
from fastapi.testclient import TestClient

for n in range(10):
    assert TestClient(app).get(f"/add/{n}").status_code == 200
with TestClient(app) as client:
    for n in range(10, 20):
        assert client.get(f"/add/{n}").status_code == 200
for n in range(20, 30):
    assert TestClient(app).get(f"/add/{n}").status_code == 200
