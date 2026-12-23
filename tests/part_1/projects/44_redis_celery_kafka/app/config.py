import os

REDIS_URL = os.getenv("REDIS_URL", "redis://redis.test:6379/0")
BROKER_URL = os.getenv("BROKER_URL", "amqp://guest:guest@rabbit.test//")
KAFKA_SERVERS = os.getenv("KAFKA_SERVERS", "kafka.test:9092")
