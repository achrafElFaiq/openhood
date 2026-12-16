from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

from claims.llm import model
from claims.policies import find_policy


@tool
def policy_limit(number: str) -> float:
    """Highest amount paid by a policy."""
    return find_policy(number)["limit"]


@tool
def covered_causes(number: str) -> list[str]:
    """Causes covered by a policy."""
    return find_policy(number)["causes"]


agent = create_react_agent(model, tools=[policy_limit, covered_causes])


def ask(question: str) -> str:
    result = agent.invoke({"messages": [("user", question)]})
    return result["messages"][-1].content
