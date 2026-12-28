import json

from aiokafka import AIOKafkaProducer

from app.config import KAFKA_SERVERS

_producer: AIOKafkaProducer | None = None


async def start() -> None:
    global _producer
    _producer = AIOKafkaProducer(bootstrap_servers=KAFKA_SERVERS)
    await _producer.start()


async def stop() -> None:
    if _producer is not None:
        await _producer.stop()


def encode(kind: str, payload: dict) -> bytes:
    return json.dumps({"kind": kind, **payload}).encode()


async def publish(kind: str, payload: dict) -> None:
    await _producer.send_and_wait("videos", encode(kind, payload))
