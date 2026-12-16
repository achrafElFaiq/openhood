from bom.stock import level

MINIMUM = 10


def suggest(ref: str) -> dict:
    return {"ref": ref, "order": MINIMUM - level(ref), "supplier": supplier(ref)}


def supplier(ref: str) -> str:
    from .suppliers import best

    return best(ref)
