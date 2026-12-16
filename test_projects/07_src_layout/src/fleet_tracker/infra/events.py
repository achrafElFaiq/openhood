import json
import os

import boto3

QUEUE_URL = os.getenv("POSITIONS_QUEUE_URL", "https://sqs.test/positions")


def publish(event: dict) -> None:
    sqs = boto3.client("sqs", region_name="eu-west-1")
    sqs.send_message(QueueUrl=QUEUE_URL, MessageBody=json.dumps(event))
