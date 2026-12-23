from fastapi import APIRouter


class Controller:
    prefix = ""

    def __init__(self):
        self.router = APIRouter(prefix=self.prefix)
        self.register()

    def register(self):
        raise NotImplementedError

    def paginate(self, rows: list, page: int, size: int = 20) -> dict:
        start = (page - 1) * size
        return {"page": page, "rows": rows[start : start + size]}
