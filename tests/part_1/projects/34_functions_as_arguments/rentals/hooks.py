import json

import boto3

queue = boto3.client("sqs", region_name="eu-west-3", aws_access_key_id="test-key", aws_secret_access_key="test-key")

by_city: dict[str, list[int]] = {}


def index_city(listing: dict) -> None:
    by_city.setdefault(listing["city"], []).append(listing["id"])


def publish(event: str, listing: dict) -> None:
    queue.send_message(QueueUrl="http://sqs.test/rentals", MessageBody=json.dumps({"event": event, "id": listing["id"]}))


def drop_city(listing: dict) -> None:
    by_city.get(listing["city"], []).remove(listing["id"])


AFTER_SAVE = [index_city, lambda listing: publish("created", listing)]
AFTER_DELETE = [drop_city, lambda listing: publish("deleted", listing)]
