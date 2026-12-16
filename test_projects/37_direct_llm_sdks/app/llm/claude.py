from anthropic import Anthropic, AsyncAnthropic

from app.config import settings
from app.llm.prompts import transcript

async_client = AsyncAnthropic(api_key=settings.anthropic_api_key)


def get_client() -> Anthropic:
    return Anthropic(api_key=settings.anthropic_api_key)


def _as_turns(messages: list[str]) -> list[dict]:
    return [{"role": "user", "content": transcript(messages)}]


def summarize(messages: list[str]) -> str:
    reply = get_client().messages.create(
        model=settings.summary_model,
        max_tokens=400,
        messages=_as_turns(messages),
    )
    return first_text(reply)


def first_text(reply) -> str:
    return next(block.text for block in reply.content if block.type == "text")


def prompt_size(messages: list[str]) -> int:
    count = get_client().messages.count_tokens(model=settings.summary_model, messages=_as_turns(messages))
    return count.input_tokens


async def stream_summary(messages: list[str]):
    async with async_client.messages.stream(
        model=settings.summary_model,
        max_tokens=400,
        messages=_as_turns(messages),
    ) as stream:
        async for text in stream.text_stream:
            yield text
