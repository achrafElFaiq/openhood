from openai import AsyncOpenAI

_openai = AsyncOpenAI(api_key="test-key")


async def embed_texts(texts: list[str]) -> list[list[float]]:
    response = await _openai.embeddings.create(model="text-embedding-3-small", input=texts)
    return [item.embedding for item in response.data]


async def embed_query(question: str) -> list[float]:
    vectors = await embed_texts([question])
    return vectors[0]
