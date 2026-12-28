import os

import requests

from shipping.carriers.base import Carrier


class RemoteCarrier(Carrier):
    url_variable: str

    def __init__(self) -> None:
        self.base_url = os.environ.get(self.url_variable, "http://carrier.test")
        self.session = requests.Session()

    def _call(self, path: str, body: dict) -> dict:
        response = self.session.post(f"{self.base_url}{path}", json=body, timeout=10)
        response.raise_for_status()
        return response.json()
