from search.cache import ResultCache
from search.index import InvertedIndex


class SearchEngine:
    def __init__(self, index: InvertedIndex, cache: ResultCache):
        self.index = index
        self.cache = cache

    async def search(self, text: str) -> list[str]:
        hits = await self.cache.get(text)
        if hits is None:
            hits = self.index.query(text)
            await self.cache.put(text, hits)
        return hits

    async def close(self) -> None:
        await self.cache.close()
