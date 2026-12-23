from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from claims import nodes
from claims.state import ClaimState


def build_graph():
    builder = StateGraph(ClaimState)
    builder.add_node("policy", nodes.load_policy)
    builder.add_node("facts", nodes.extract_facts)
    builder.add_node("cover", nodes.check_cover)
    builder.add_node("letter", nodes.LetterWriter("The claims team"))
    builder.add_edge(START, "policy")
    builder.add_edge("policy", "facts")
    builder.add_edge("facts", "cover")
    builder.add_conditional_edges("cover", nodes.next_step, {"done": END, "write": "letter"})
    builder.add_edge("letter", END)
    return builder.compile(checkpointer=InMemorySaver())


graph = build_graph()
