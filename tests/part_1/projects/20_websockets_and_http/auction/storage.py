import os

from motor.motor_asyncio import AsyncIOMotorClient

client = AsyncIOMotorClient(os.getenv("MONGO_URL", "mongodb://mongo.test"))
bids = client["auction"]["bids"]


async def ensure_indexes():
    await bids.create_index("lot_id")


async def highest(lot_id: str):
    return await bids.find_one({"lot_id": lot_id}, {"_id": 0}, sort=[("amount", -1)])


async def insert(bid: dict):
    await bids.insert_one(dict(bid))
