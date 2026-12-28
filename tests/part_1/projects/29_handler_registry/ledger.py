ENTRIES: list[dict] = []


def record(kind: str, amount: int) -> dict:
    entry = {"kind": kind, "amount": amount}
    ENTRIES.append(entry)
    return entry
