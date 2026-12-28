from pathlib import Path

import boto3

from box_office.settings import AWS, BUCKET


class S3Posters:
    def __init__(self) -> None:
        self.bucket = boto3.resource("s3", **AWS).Bucket(BUCKET)

    def put_object(self, name: str, data: bytes) -> None:
        self.bucket.Object(f"posters/{name}").put(Body=data)

    def names(self) -> list[str]:
        return [summary.key for summary in self.bucket.objects.filter(Prefix="posters/")]


class FolderPosters:
    def __init__(self, folder: str = "/tmp/posters") -> None:
        self.folder = Path(folder)

    def put_object(self, name: str, data: bytes) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / name).write_bytes(data)

    def names(self) -> list[str]:
        return [path.name for path in self.folder.glob("*")]
