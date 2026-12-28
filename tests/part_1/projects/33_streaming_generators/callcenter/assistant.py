import json
from collections.abc import AsyncIterator

from litellm import acompletion

from .tracing import async_span

MODEL = "gpt-4o-mini"


async def answer(question: str) -> AsyncIterator[str]:
    async with async_span("assistant"):
        stream = await acompletion(model=MODEL, messages=build_messages(question), stream=True)
        async for part in stream:
            yield part.choices[0].delta.content or ""


def build_messages(question: str) -> list[dict]:
    return [{"role": "system", "content": "You help call center agents."}, {"role": "user", "content": question}]


def event(name: str, data: str) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


async def as_events(tokens: AsyncIterator[str]) -> AsyncIterator[str]:
    yield event("start", MODEL)
    async for token in tokens:
        yield event("token", token)
    yield event("end", "")
