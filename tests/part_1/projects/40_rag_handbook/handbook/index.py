import os
from uuid import uuid4

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams


def connect() -> AsyncQdrantClient:
    return AsyncQdrantClient(url=os.getenv("QDRANT_URL", "http://qdrant.test:6333"), check_compatibility=False)


class HandbookIndex:
    def __init__(self, client: AsyncQdrantClient, collection: str):
        self.client = client
        self.collection = collection

    async def ensure_collection(self) -> None:
        if not await self.client.collection_exists(self.collection):
            await self.client.create_collection(
                self.collection, vectors_config=VectorParams(size=1536, distance=Distance.COSINE)
            )

    def _point(self, vector: list[float], text: str, source: str) -> PointStruct:
        return PointStruct(id=str(uuid4()), vector=vector, payload={"text": text, "source": source})

    async def add(self, texts: list[str], vectors: list[list[float]], source: str) -> None:
        points = [self._point(v, t, source) for t, v in zip(texts, vectors)]
        await self.client.upsert(self.collection, points=points)

    async def search(self, vector: list[float], limit: int = 20) -> list[dict]:
        found = await self.client.query_points(self.collection, query=vector, limit=limit)
        return [point.payload for point in found.points]
