from collections.abc import AsyncIterator

import openai
from openai import AsyncOpenAI

from app.config import settings
from app.llm import usage
from app.llm.prompts import build_messages

client = openai.OpenAI(api_key=settings.openai_api_key)
aclient = AsyncOpenAI(api_key=settings.openai_api_key)


def is_flagged(text: str) -> bool:
    result = client.moderations.create(model="omni-moderation-latest", input=text)
    return result.results[0].flagged


def classify(subject: str, body: str) -> str:
    quick = client.with_options(timeout=5, max_retries=0)
    completion = quick.chat.completions.create(
        model=settings.draft_model,
        messages=build_messages(subject, f"One word category for: {body}"),
    )
    usage.completions.create(model=settings.draft_model, tokens=completion.usage.total_tokens)
    return completion.choices[0].message.content


async def draft(subject: str, body: str, tone: str) -> str:
    response = await aclient.responses.create(
        model=settings.draft_model,
        instructions=f"Write a {tone} reply.",
        input=f"{subject}\n{body}",
    )
    return response.output_text


async def draft_tokens(subject: str, body: str) -> AsyncIterator[str]:
    stream = await aclient.chat.completions.create(
        model=settings.draft_model,
        messages=build_messages(subject, body),
        stream=True,
    )
    async for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content:
            yield chunk.choices[0].delta.content
