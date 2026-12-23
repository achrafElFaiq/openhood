from langchain_openai import ChatOpenAI

model = ChatOpenAI(model="gpt-4o-mini", api_key="test-key")


async def complete(prompt: str) -> str:
    message = await model.ainvoke(prompt)
    return message.content
