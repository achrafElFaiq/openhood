from .client import MODEL, client
from .prompts import with_system


async def answer(messages: list[dict]) -> str:
    completion = await client.chat.completions.create(model=MODEL, messages=with_system(messages))
    return completion.choices[0].message.content or ""


async def stream_answer(messages: list[dict]):
    chunks = await client.chat.completions.create(model=MODEL, messages=with_system(messages), stream=True)
    async for chunk in chunks:
        yield f"data: {chunk.choices[0].delta.content or ''}\n\n"
