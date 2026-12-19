from anthropic import Anthropic, AsyncAnthropic, APIStatusError
from .config import ANTHROPIC_URL, ANTHROPIC_KEY
from .raw_openai import get_weather, add

client = Anthropic(api_key=ANTHROPIC_KEY, base_url=ANTHROPIC_URL, timeout=20)
aclient = AsyncAnthropic(api_key=ANTHROPIC_KEY, base_url=ANTHROPIC_URL, timeout=20)
MODEL = "claude-sonnet-4-5"
TOOLS = [
    {"name": "get_weather", "input_schema": {"type": "object", "properties": {"city": {"type": "string"}}}},
    {"name": "add", "input_schema": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}}},
]


def claude(prompt: str) -> str:
    r = client.messages.create(model=MODEL, max_tokens=100, messages=[{"role": "user", "content": prompt}])
    return r.content[0].text


async def aclaude(prompt: str) -> str:
    r = await aclient.messages.create(model=MODEL, max_tokens=100, messages=[{"role": "user", "content": prompt}])
    return r.content[0].text


async def claude_stream(prompt: str):
    async with aclient.messages.stream(model=MODEL, max_tokens=100, messages=[{"role": "user", "content": prompt}]) as s:
        async for t in s.text_stream:
            yield t


def use_tool(name: str, args: dict) -> str:
    return str({"get_weather": get_weather, "add": add}[name](**args))


async def claude_tools(prompt: str) -> str:
    msgs = [{"role": "user", "content": prompt}]
    while True:
        async with aclient.messages.stream(model=MODEL, max_tokens=100, messages=msgs, tools=TOOLS) as s:
            m = await s.get_final_message()
        if m.stop_reason != "tool_use":
            return m.content[0].text
        msgs.append({"role": "assistant", "content": [{"type": "tool_use", "id": b.id, "name": b.name, "input": b.input} for b in m.content]})
        msgs.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": b.id, "content": use_tool(b.name, b.input)} for b in m.content]})


async def claude_guarded(prompt: str) -> str:
    try:
        return await aclaude(prompt)
    except APIStatusError as e:
        return f"handled {e.status_code}"
