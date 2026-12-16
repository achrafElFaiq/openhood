from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from auction.bids import BidError, place_bid
from auction.connections import manager
from auction.http import router as lots_router
from auction.storage import ensure_indexes
from auction.support import router as support_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_indexes()
    yield


app = FastAPI(title="Auction house", lifespan=lifespan)
app.include_router(lots_router)
app.include_router(support_router, prefix="/support")


@app.websocket("/ws/lots/{lot_id}")
async def bidding(websocket: WebSocket, lot_id: str):
    await manager.connect(lot_id, websocket)
    try:
        while True:
            offer = await websocket.receive_json()
            try:
                bid = await place_bid(lot_id, offer["bidder"], offer["amount"])
            except BidError as error:
                await websocket.send_json({"error": str(error)})
                continue
            await manager.broadcast(lot_id, bid)
    except WebSocketDisconnect:
        manager.disconnect(lot_id, websocket)
