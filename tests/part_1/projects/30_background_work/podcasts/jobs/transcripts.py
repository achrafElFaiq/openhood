import asyncio

import openai

client = openai.AsyncOpenAI(api_key="test-key")


async def transcribe(path: str) -> str:
    with open(path, "rb") as audio:
        result = await client.audio.transcriptions.create(model="whisper-1", file=audio)
    return result.text


async def chapters(text: str) -> str:
    answer = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": f"List the chapters of this transcript:\n{text}"}],
    )
    return answer.choices[0].message.content


async def keywords(text: str) -> list[str]:
    await asyncio.sleep(0)
    return sorted({word for word in text.split() if len(word) > 8})


async def describe(path: str) -> dict:
    text = await transcribe(path)
    async with asyncio.TaskGroup() as group:
        outline = group.create_task(chapters(text))
        words = group.create_task(keywords(text))
    return {"chapters": outline.result(), "keywords": words.result()}
