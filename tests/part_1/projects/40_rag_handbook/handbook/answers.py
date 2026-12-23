from fastapi import Depends, Request
from langchain_openai import ChatOpenAI

from handbook.embeddings import embed_query
from handbook.index import HandbookIndex
from handbook.ranking import drop_duplicates, rerank


def get_index(request: Request) -> HandbookIndex:
    return request.app.state.index


class AnswerService:
    def __init__(self, index: HandbookIndex = Depends(get_index)):
        self.index = index
        self.llm = ChatOpenAI(model="gpt-4o", api_key="test-key")

    async def retrieve(self, question: str) -> list[dict]:
        vector = await embed_query(question)
        passages = await self.index.search(vector)
        return await rerank(question, drop_duplicates(passages))

    async def answer(self, question: str) -> dict:
        passages = await self.retrieve(question)
        context = "\n\n".join(p["text"] for p in passages)
        message = await self.llm.ainvoke(f"Context:\n{context}\n\nQuestion: {question}")
        return {"answer": message.content, "sources": sorted({p["source"] for p in passages})}
