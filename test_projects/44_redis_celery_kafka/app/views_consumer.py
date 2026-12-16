import asyncio
import json

from aiokafka import AIOKafkaConsumer

from app.cache import redis
from app.config import KAFKA_SERVERS


async def handle(event: dict) -> None:
    if event["kind"] == "viewed":
        await redis.hincrby("views", event["video"], 1)


async def main() -> None:
    consumer = AIOKafkaConsumer("videos", bootstrap_servers=KAFKA_SERVERS, group_id="views")
    await consumer.start()
    try:
        async for message in consumer:
            await handle(json.loads(message.value))
    finally:
        await consumer.stop()


if __name__ == "__main__":
    asyncio.run(main())
