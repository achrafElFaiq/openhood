from dataclasses import dataclass, field


@dataclass
class Ledger:
    entries: dict[str, dict] = field(default_factory=dict)

    def post(self, charge_id: str, amount: int) -> None:
        self.entries[charge_id] = {"amount": amount, "refunded": False}

    def get(self, charge_id: str) -> dict | None:
        return self.entries.get(charge_id)

    def mark_refunded(self, charge_id: str) -> None:
        self.entries[charge_id]["refunded"] = True


ledger = Ledger()
