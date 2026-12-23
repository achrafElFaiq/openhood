import requests


def send(event: str, **fields) -> None:
    requests.post("http://audit.test/events", json={"event": event, **fields}, timeout=2)


def mask(account_id: str) -> str:
    return f"***{account_id[-3:]}"
