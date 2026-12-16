from fastapi import APIRouter, HTTPException

from auction.bids import BidError, place_bid
from auction.connections import manager
from auction.storage import highest

router = APIRouter(prefix="/lots", tags=["lots"])


@router.get("/{lot_id}/best")
async def best_bid(lot_id: str):
    return await highest(lot_id) or {}


@router.get("/{lot_id}/watchers")
async def watchers(lot_id: str):
    return {"watching": len(manager.rooms.get(lot_id, ()))}


@router.post("/{lot_id}/bids", status_code=201)
async def bid_over_http(lot_id: str, bidder: str, amount: int):
    try:
        bid = await place_bid(lot_id, bidder, amount)
    except BidError as error:
        raise HTTPException(status_code=409, detail=str(error))
    await manager.broadcast(lot_id, bid)
    return bid
