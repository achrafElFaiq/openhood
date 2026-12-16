CATALOGUE = {"A1": "blue running shoes", "B7": "red rain jacket", "C3": "blue wool hat"}


def tokenize(text: str) -> list[str]:
    return text.lower().split()


class InvertedIndex:
    def __init__(self):
        self.products: dict[str, str] = {}
        self.postings: dict[str, set[str]] = {}

    def add(self, sku: str, text: str) -> None:
        self.products[sku] = text
        for token in tokenize(text):
            self.postings.setdefault(token, set()).add(sku)

    def query(self, text: str) -> list[str]:
        found = [self.postings.get(token, set()) for token in tokenize(text)]
        return sorted(set.intersection(*found)) if found else []

    def lookup(self, sku: str) -> str | None:
        return self.products.get(sku)

    def stats(self) -> dict:
        return {"products": len(self.products), "tokens": len(self.postings)}


def load_index() -> InvertedIndex:
    index = InvertedIndex()
    for sku, text in CATALOGUE.items():
        index.add(sku, text)
    return index
