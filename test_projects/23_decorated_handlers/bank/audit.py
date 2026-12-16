import json

from aiokafka import AIOKafkaProducer

TOPIC = "audit"


def encode(action: str, payload) -> bytes:
    return json.dumps({"action": action, "payload": payload}, default=str).encode()


async def record(action: str, payload) -> None:
    producer = AIOKafkaProducer(bootstrap_servers="kafka.test:9092")
    await producer.start()
    try:
        await producer.send_and_wait(TOPIC, encode(action, payload))
    finally:
        await producer.stop()
