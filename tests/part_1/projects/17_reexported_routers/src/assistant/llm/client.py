import os

from openai import AsyncOpenAI

MODEL = "gpt-4o-mini"

client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY", "test-key"))


async def list_models() -> list[str]:
    page = await client.models.list()
    return [model.id for model in page.data]
