from functools import partial

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from rentals import catalogue, hooks
from rentals.ranking import distance, is_visible, popularity
from rentals.retry import with_retry
from rentals.sources import SupplierClient, fetch_reviews
from rentals.text import clean_title

app = FastAPI(title="Holiday rentals")


class Listing(BaseModel):
    title: str
    city: str
    nights: int = 1
    latitude: float = 0
    longitude: float = 0


@app.get("/listings/popular")
def popular(limit: int = 10):
    return sorted(filter(is_visible, catalogue.LISTINGS), key=popularity, reverse=True)[:limit]


@app.get("/listings/nearby")
def nearby(latitude: float, longitude: float):
    here = (latitude, longitude)
    return sorted(catalogue.LISTINGS, key=lambda listing: distance(listing, here))


@app.post("/listings", status_code=201)
def create_listing(listing: Listing):
    saved = catalogue.add({**listing.model_dump(), "title": clean_title(listing.title)}, on_saved=hooks.AFTER_SAVE)
    return saved


@app.get("/listings/{listing_id}/reviews")
async def reviews(listing_id: int):
    load = partial(fetch_reviews, listing_id, limit=20)
    found = await with_retry(load, attempts=2)
    if not found:
        raise HTTPException(404)
    return found


@app.post("/imports/{supplier}")
async def import_listings(supplier: str):
    client = SupplierClient(supplier)
    rows = await with_retry(client.listings, on_error=client.report)
    return {"imported": sum(map(catalogue.upsert, rows))}


def listings_in(city: str, limit: int = 20):
    return [listing for listing in catalogue.LISTINGS if listing["city"] == city][:limit]


app.add_api_route("/paris", partial(listings_in, "Paris"), methods=["GET"], name="paris")
app.add_api_route("/lisbon", partial(listings_in, "Lisbon"), methods=["GET"], name="lisbon")
