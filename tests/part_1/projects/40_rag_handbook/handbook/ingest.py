from handbook.chunking import split
from handbook.embeddings import embed_texts
from handbook.index import HandbookIndex

BATCH = 64


async def ingest(index: HandbookIndex, source: str, text: str) -> None:
    chunks = split(text)
    for start in range(0, len(chunks), BATCH):
        batch = chunks[start : start + BATCH]
        await index.add(batch, await embed_texts(batch), source)
