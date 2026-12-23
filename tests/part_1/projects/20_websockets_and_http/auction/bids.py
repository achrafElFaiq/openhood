from auction import storage


class BidError(ValueError):
    pass


async def place_bid(lot_id: str, bidder: str, amount: int) -> dict:
    check_amount(amount, await storage.highest(lot_id))
    bid = {"lot_id": lot_id, "bidder": bidder, "amount": amount}
    await storage.insert(bid)
    return bid


def check_amount(amount: int, best: dict | None) -> None:
    if best and amount <= best["amount"]:
        raise BidError("Bid too low")
