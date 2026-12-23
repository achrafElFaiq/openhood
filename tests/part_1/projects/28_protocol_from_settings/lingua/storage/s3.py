import boto3
from botocore.exceptions import ClientError


class S3Store:
    def __init__(self, bucket: str):
        self._bucket = bucket
        self._s3 = boto3.client("s3", region_name="eu-west-1")

    def save(self, key: str, text: str) -> None:
        self._s3.put_object(Bucket=self._bucket, Key=key, Body=text.encode())

    def load(self, key: str) -> str | None:
        try:
            found = self._s3.get_object(Bucket=self._bucket, Key=key)
        except ClientError:
            return None
        return found["Body"].read().decode()
