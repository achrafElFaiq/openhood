from langchain.agents import create_agent
from langchain_anthropic import ChatAnthropic
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from .config import OPENAI_URL, OPENAI_KEY, ANTHROPIC_URL, ANTHROPIC_KEY
from .raw_openai import Verdict

llm = ChatOpenAI(model="gpt-4o-mini", api_key=OPENAI_KEY, base_url=OPENAI_URL, timeout=20)
claude = ChatAnthropic(model="claude-sonnet-4-5", api_key=ANTHROPIC_KEY, base_url=ANTHROPIC_URL, timeout=20)


def shout(text: str) -> str:
    return text.upper()


chain = ChatPromptTemplate.from_messages([("system", "be brief"), ("user", "{q}")]) | llm | StrOutputParser() | RunnableLambda(shout)


@tool
def lookup_weather(city: str) -> str:
    """Weather of a city."""
    return f"rain in {city}"


@tool
async def add_numbers(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b


agent = create_agent(llm, [lookup_weather, add_numbers])
claude_agent = create_agent(claude, [lookup_weather, add_numbers])


async def lc_chat(prompt: str) -> str:
    return (await llm.ainvoke(prompt)).content


def lc_sync(prompt: str) -> str:
    return claude.invoke(prompt).content


async def lc_stream(prompt: str):
    async for c in chain.astream({"q": prompt}):
        yield c


async def lc_tokens(prompt: str):
    async for c in llm.astream(prompt):
        yield c.text


def lc_batch(prompts: list[str]) -> list[str]:
    return chain.batch([{"q": p} for p in prompts])


async def lc_abatch(prompts: list[str]) -> list[str]:
    return await chain.abatch([{"q": p} for p in prompts])


async def lc_agent(prompt: str, who: str = "openai") -> str:
    r = await (agent if who == "openai" else claude_agent).ainvoke({"messages": [("user", prompt)]})
    return r["messages"][-1].text


async def lc_structured(prompt: str) -> Verdict:
    return await llm.with_structured_output(Verdict, method="function_calling").ainvoke(prompt)
