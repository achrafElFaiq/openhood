import boto3


class TripArchive:
    def __init__(self, bucket: str):
        self.bucket = bucket

    def key(self, truck: str, day: str) -> str:
        return f"{truck}/{day}.geojson"

    def read(self, truck: str, day: str) -> bytes:
        s3 = boto3.client("s3")
        return s3.get_object(Bucket=self.bucket, Key=self.key(truck, day))["Body"].read()
