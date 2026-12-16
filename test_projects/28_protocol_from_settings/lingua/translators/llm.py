from openai import AsyncOpenAI


class LlmTranslator:
    def __init__(self, key: str, model: str = "gpt-4o-mini"):
        self._client = AsyncOpenAI(api_key=key)
        self._model = model

    async def translate(self, text: str, target: str) -> str:
        completion = await self._client.chat.completions.create(
            model=self._model,
            messages=self._messages(text, target),
        )
        return completion.choices[0].message.content or ""

    def _messages(self, text: str, target: str) -> list[dict]:
        return [
            {"role": "system", "content": f"Translate the user's text to {target}."},
            {"role": "user", "content": text},
        ]
