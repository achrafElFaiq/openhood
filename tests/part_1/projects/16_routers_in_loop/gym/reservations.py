import json

import boto3

from gym import timetable

QUEUE_URL = "https://sqs.eu-west-3.amazonaws.com/000000000000/bookings"


def publish(event: dict) -> None:
    sqs = boto3.client("sqs", region_name="eu-west-3")
    sqs.send_message(QueueUrl=QUEUE_URL, MessageBody=json.dumps(event))


def book(member: str, class_id: int) -> dict:
    chosen = timetable.find(class_id)
    if chosen is None:
        raise LookupError(class_id)
    booking = {"member": member, "class": chosen["name"]}
    publish(booking)
    return booking
