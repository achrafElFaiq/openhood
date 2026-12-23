import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from contracts.integrations.documents import DocumentStore
from contracts.integrations.registry import CompanyRegistry
from contracts.llm.gateway import LLMGateway

PARTY = re.compile(r"between (?P<party>[A-Z][\w ]+?) and")


class ReviewState(TypedDict, total=False):
    document: str
    text: str
    party: str
    party_status: str
    review: str


class ReviewFlow:
    def __init__(self, gateway: LLMGateway, documents: DocumentStore, registry: CompanyRegistry):
        self.gateway = gateway
        self.documents = documents
        self.registry = registry
        self.graph = self._build()

    def _build(self):
        builder = StateGraph(ReviewState)
        builder.add_node("load", self.load)
        builder.add_node("find_party", self.find_party)
        builder.add_node("check_party", self.check_party)
        builder.add_node("write_review", self.write_review)
        builder.add_edge(START, "load")
        builder.add_edge("load", "find_party")
        builder.add_conditional_edges("find_party", self.has_party, {True: "check_party", False: "write_review"})
        builder.add_edge("check_party", "write_review")
        builder.add_edge("write_review", END)
        return builder.compile()

    async def load(self, state: ReviewState) -> dict:
        return {"text": await self.documents.text(state["document"])}

    def find_party(self, state: ReviewState) -> dict:
        match = PARTY.search(state["text"])
        return {"party": match.group("party") if match else ""}

    def has_party(self, state: ReviewState) -> bool:
        return bool(state["party"])

    async def check_party(self, state: ReviewState) -> dict:
        return {"party_status": await self.registry.status(state["party"])}

    async def write_review(self, state: ReviewState) -> dict:
        status = state.get("party_status", "not checked")
        review = await self.gateway.complete(f"Review this contract. Party status: {status}\n\n{state['text']}")
        return {"review": review}

    async def run(self, document: str) -> str:
        final = await self.graph.ainvoke({"document": document})
        return final["review"]
