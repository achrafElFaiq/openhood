from fastapi import FastAPI, HTTPException

from shipping.carriers import get_carrier
from shipping.carriers.pickup import StorePickup
from shipping.schemas import Parcel

app = FastAPI(title="Shipping")


@app.get("/carriers/{code}/quote")
def quote(code: str, weight: float, country: str = "FR"):
    carrier = get_carrier(code)
    return {"carrier": carrier.name, "price": carrier.quote(weight, country)}


@app.post("/carriers/{code}/shipments", status_code=201)
def create_shipment(code: str, parcel: Parcel):
    try:
        return get_carrier(code).ship(parcel)
    except ValueError as error:
        raise HTTPException(422, str(error))


@app.post("/pickups", status_code=201)
def create_pickup(parcel: Parcel):
    return StorePickup(store="Lyon").ship(parcel)


@app.get("/pickups/hours")
def pickup_hours():
    return StorePickup.opening_hours()
