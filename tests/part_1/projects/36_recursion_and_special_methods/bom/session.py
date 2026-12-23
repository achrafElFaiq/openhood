import requests


class ErpSession:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.http = requests.Session()
            cls._instance.token = cls._instance._login()
        return cls._instance

    def _login(self) -> str:
        return self.http.post("http://erp.test/login", json={"user": "bom", "password": "test-key"}).json()["token"]

    def push(self, refs: list[str]) -> dict:
        response = self.http.put("http://erp.test/parts", json=refs, headers={"Authorization": self.token})
        return {"status": response.status_code}
