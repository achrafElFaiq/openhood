import io

import boto3

from box_office.settings import AWS, BUCKET

s3 = boto3.client("s3", **AWS)


def save_ticket(order_id: str, pdf: bytes) -> str:
    key = ticket_key(order_id)
    s3.put_object(Bucket=BUCKET, Key=key, Body=pdf, ContentType="application/pdf")
    return key


def ticket_key(order_id: str) -> str:
    return f"tickets/{order_id}.pdf"


def ticket_url(order_id: str) -> str:
    return s3.generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": ticket_key(order_id)}, ExpiresIn=600
    )


def read_ticket(order_id: str) -> bytes:
    buffer = io.BytesIO()
    s3.download_fileobj(BUCKET, ticket_key(order_id), buffer)
    return buffer.getvalue()


def ticket_pages():
    paginator = s3.get_paginator("list_objects_v2")
    return paginator.paginate(Bucket=BUCKET, Prefix="tickets/")


def count_tickets() -> int:
    return sum(page["KeyCount"] for page in ticket_pages())
