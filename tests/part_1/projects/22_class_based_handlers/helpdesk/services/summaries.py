from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI


class Summarizer:
    def __init__(self, model: str):
        prompt = ChatPromptTemplate.from_messages([("system", "Summarise this ticket."), ("human", "{text}")])
        self.chain = prompt | ChatOpenAI(model=model, api_key="test-key")

    async def run(self, text: str) -> str:
        message = await self.chain.ainvoke({"text": text})
        return message.content
