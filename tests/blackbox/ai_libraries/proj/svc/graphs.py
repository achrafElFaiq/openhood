import operator
from typing import Annotated, TypedDict
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Send, interrupt, Command
from .raw_openai import aask, ask
from .raw_anthropic import aclaude
from .lc import llm


class State(TypedDict, total=False):
    q: str
    kind: str
    parts: Annotated[list[str], operator.add]
    answer: str


def classify(state: State) -> dict:
    return {"kind": "split" if "split" in state["q"] else "single"}


def route(state: State):
    if state["kind"] == "split":
        return [Send("worker", {"q": f"{state['q']} part{i}"}) for i in range(3)]
    return "single"


async def worker(state: State) -> dict:
    return {"parts": [await aask(state["q"])]}


async def single(state: State) -> dict:
    return {"parts": [await aclaude(state["q"])]}


def finish(state: State) -> dict:
    return {"answer": " / ".join(sorted(state["parts"]))}


def build():
    g = StateGraph(State)
    for f in (classify, worker, single, finish):
        g.add_node(f)
    g.add_edge(START, "classify")
    g.add_conditional_edges("classify", route, ["worker", "single"])
    g.add_edge("worker", "finish")
    g.add_edge("single", "finish")
    g.add_edge("finish", END)
    return g.compile()


graph = build()


def sync_a(state: State) -> dict:
    return {"parts": [ask(state["q"] + " left")]}


def sync_b(state: State) -> dict:
    return {"parts": [ask(state["q"] + " right")]}


s = StateGraph(State)
s.add_node(sync_a); s.add_node(sync_b); s.add_node(finish)
s.add_edge(START, "sync_a"); s.add_edge(START, "sync_b")
s.add_edge(["sync_a", "sync_b"], "finish")
sync_graph = s.compile()


async def talk(state: State) -> dict:
    r = await llm.ainvoke(state["q"])
    return {"answer": r.content}


t = StateGraph(State)
t.add_node(talk); t.add_edge(START, "talk")
token_graph = t.compile()


def review(state: State) -> dict:
    ok = interrupt("approve?")
    return {"answer": f"{state['answer']} approved={ok}"}


h = StateGraph(State)
h.add_node(talk); h.add_node(review)
h.add_edge(START, "talk"); h.add_edge("talk", "review")
human_graph = h.compile(checkpointer=InMemorySaver())


async def run_graph(q: str) -> str:
    return (await graph.ainvoke({"q": q}))["answer"]


def run_sync_graph(q: str) -> str:
    return sync_graph.invoke({"q": q})["answer"]


async def graph_tokens(q: str):
    async for m, _ in token_graph.astream({"q": q}, stream_mode="messages"):
        yield m.text


async def start_human(thread: str, q: str) -> str:
    r = await human_graph.ainvoke({"q": q}, {"configurable": {"thread_id": thread}})
    return r["__interrupt__"][0].value


async def resume_human(thread: str, ok: bool) -> str:
    r = await human_graph.ainvoke(Command(resume=ok), {"configurable": {"thread_id": thread}})
    return r["answer"]
