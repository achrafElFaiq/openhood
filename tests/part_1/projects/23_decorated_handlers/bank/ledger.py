class Ledger:
    def __init__(self):
        self.balances = {"FR01": 1200, "FR02": 80}

    def balance(self, iban: str) -> int:
        return self.balances.get(iban, 0)

    def post(self, source: str, target: str, amount: int) -> None:
        self.balances[source] = self.balance(source) - amount
        self.balances[target] = self.balance(target) + amount


ledger = Ledger()
