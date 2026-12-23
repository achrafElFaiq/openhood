from collections.abc import AsyncIterator
from dataclasses import dataclass

import litellm
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI

from contracts.llm.resilience import resilient


class OpenAIProvider:
    def __init__(self, client: AsyncOpenAI, model: str = "gpt-4o"):
        self.client = client
        self.model = model

    @resilient
    async def complete(self, prompt: str) -> str:
        answer = await self.client.chat.completions.create(model=self.model, messages=as_messages(prompt))
        return answer.choices[0].message.content

    async def stream(self, prompt: str) -> AsyncIterator[str]:
        chunks = await self.client.chat.completions.create(
            model=self.model, messages=as_messages(prompt), stream=True
        )
        async for chunk in chunks:
            yield chunk.choices[0].delta.content or ""


class AnthropicProvider:
    def __init__(self, client: AsyncAnthropic):
        self.client = client

    @resilient
    async def complete(self, prompt: str) -> str:
        answer = await self.client.messages.create(
            model="claude-sonnet-4-5", max_tokens=1000, messages=as_messages(prompt)
        )
        return answer.content[0].text


@dataclass
class LiteLLMProvider:
    model: str

    async def complete(self, prompt: str) -> str:
        answer = await litellm.acompletion(model=self.model, messages=as_messages(prompt), num_retries=1)
        return answer.choices[0].message.content


def as_messages(prompt: str) -> list[dict]:
    return [{"role": "user", "content": prompt}]
