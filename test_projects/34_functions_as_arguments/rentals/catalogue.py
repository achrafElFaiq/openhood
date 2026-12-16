from collections.abc import Callable, Iterable

from rentals.timing import timed

LISTINGS: list[dict] = []


def next_id() -> int:
    return max((listing["id"] for listing in LISTINGS), default=0) + 1


@timed
def add(listing: dict, on_saved: Iterable[Callable[[dict], None]] = ()) -> dict:
    listing["id"] = next_id()
    LISTINGS.append(listing)
    for hook in on_saved:
        hook(listing)
    return listing


def upsert(listing: dict) -> int:
    for position, known in enumerate(LISTINGS):
        if known["id"] == listing["id"]:
            LISTINGS[position] = listing
            return 0
    LISTINGS.append(listing)
    return 1
