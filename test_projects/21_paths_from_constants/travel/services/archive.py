import boto3

BUCKET = "travel-bookings"


def archive_booking(reference: str, body: str) -> str:
    key = f"bookings/{reference}.json"
    s3 = boto3.client("s3", region_name="eu-west-3")
    s3.put_object(Bucket=BUCKET, Key=key, Body=body.encode())
    return key
