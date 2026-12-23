import cohere

co = cohere.AsyncClientV2(api_key="test-key")


async def rerank(question: str, passages: list[dict], keep: int = 5) -> list[dict]:
    if len(passages) <= keep:
        return passages
    ranked = await co.rerank(
        model="rerank-v3.5", query=question, documents=[p["text"] for p in passages], top_n=keep
    )
    return [passages[r.index] for r in ranked.results]


def drop_duplicates(passages: list[dict]) -> list[dict]:
    seen: set[str] = set()
    unique = []
    for passage in passages:
        if passage["text"] not in seen:
            seen.add(passage["text"])
            unique.append(passage)
    return unique
