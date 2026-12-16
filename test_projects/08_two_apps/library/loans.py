from library.catalog import BOOKS


class NoCopyLeft(Exception):
    pass


class LoanDesk:
    def __init__(self):
        self.loans: list[tuple[str, str]] = []

    def borrow(self, isbn: str, member: str) -> int:
        if self.available(isbn) < 1:
            raise NoCopyLeft(isbn)
        self.loans.append((isbn, member))
        return self.available(isbn)

    def available(self, isbn: str) -> int:
        owned = BOOKS.get(isbn, {}).get("copies", 0)
        return owned - sum(1 for loaned, _ in self.loans if loaned == isbn)


desk = LoanDesk()
