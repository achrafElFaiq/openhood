"""TestClient is a server that lets every status code pass."""
from app import app
from fastapi.testclient import TestClient

with TestClient(app) as client:
    for code in (201, 600, 799, 999):
        assert client.get(f"/status/{code}").status_code == code
