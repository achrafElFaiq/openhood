from openai import AsyncOpenAI

SYSTEM_PROMPT = "You answer questions about customer tickets."


def build_messages(history: list[dict], question: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": question}]


class Assistant:
    def __init__(self, api_key: str, model: str) -> None:
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model

    async def answer(self, history: list[dict], question: str) -> str:
        completion = await self.client.chat.completions.create(
            model=self.model,
            messages=build_messages(history, question),
        )
        return completion.choices[0].message.content or ""

    async def close(self) -> None:
        await self.client.close()
