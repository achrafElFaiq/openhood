"""The app is started three times in one process; the second time, its folder is away and a file has its place."""
import os
from pathlib import Path

from app import app
from fastapi.testclient import TestClient

DATA = Path(os.environ["OPENHOOD_DATA"])
AWAY = DATA.with_name("away")


def start_and_send(first):
    with TestClient(app) as client:
        for n in range(first, first + 10):
            assert client.get(f"/add/{n}").json() == n + 1


start_and_send(0)
DATA.rename(AWAY)
DATA.write_text("not a folder")
start_and_send(10)
DATA.unlink()
AWAY.rename(DATA)
start_and_send(20)
