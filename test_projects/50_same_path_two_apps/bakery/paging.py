from dataclasses import dataclass


@dataclass
class Page:
    limit: int = 20
    offset: int = 0

    def cut(self, rows: list) -> list:
        return rows[self.offset : self.offset + self.limit]
