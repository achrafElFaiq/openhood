from __future__ import annotations


class Quote:
    def __init__(self, amount: float):
        self.amount = amount

    def __add__(self, other: Quote) -> Quote:
        return Quote(self.amount + other.amount)

    def __ge__(self, other: float) -> bool:
        return self.amount >= other


class Discount:
    def __init__(self, threshold: float, rate: float):
        self.threshold = threshold
        self.rate = rate

    def __call__(self, quote: Quote) -> Quote:
        if quote >= self.threshold:
            return Quote(self._reduced(quote.amount))
        return quote

    def _reduced(self, amount: float) -> float:
        return round(amount * (1 - self.rate), 2)
