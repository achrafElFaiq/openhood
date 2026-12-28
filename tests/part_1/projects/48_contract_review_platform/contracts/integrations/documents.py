import asyncio


class DocumentStore:
    def __init__(self, client, bucket: str):
        self.client = client
        self.bucket = bucket

    async def save(self, key: str, data: bytes) -> None:
        await asyncio.to_thread(self.client.put_object, Bucket=self.bucket, Key=key, Body=data)

    async def text(self, key: str) -> str:
        return await asyncio.to_thread(self._read, key)

    def _read(self, key: str) -> str:
        stored = self.client.get_object(Bucket=self.bucket, Key=key)
        return stored["Body"].read().decode()

    def link(self, key: str) -> str:
        return self.client.generate_presigned_url("get_object", Params={"Bucket": self.bucket, "Key": key})
