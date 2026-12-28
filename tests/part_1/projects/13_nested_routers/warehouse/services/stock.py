import os

from sqlalchemy import create_engine, text

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://wms:wms@db.test/wms")


class StockService:
    def __init__(self, url: str):
        self.engine = create_engine(url)

    def contents(self, zone_id: str, bin_id: str):
        query = text("SELECT sku, quantity FROM bins WHERE zone = :zone AND bin = :bin")
        with self.engine.connect() as conn:
            rows = conn.execute(query, {"zone": zone_id, "bin": bin_id})
            return [dict(row._mapping) for row in rows]

    def move(self, zone_id: str, source: str, target: str, sku: str, quantity: int):
        self._check_available(self.contents(zone_id, source), sku, quantity)
        with self.engine.begin() as conn:
            conn.execute(
                text("INSERT INTO moves (source, target, sku, quantity) VALUES (:s, :t, :k, :q)"),
                {"s": source, "t": target, "k": sku, "q": quantity},
            )
        return {"from": source, "to": target, "sku": sku, "quantity": quantity}

    @staticmethod
    def _check_available(rows, sku: str, quantity: int):
        held = sum(row["quantity"] for row in rows if row["sku"] == sku)
        if held < quantity:
            raise ValueError("Not enough stock")


def get_stock() -> StockService:
    return StockService(DATABASE_URL)
