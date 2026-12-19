import asyncio, json
from concurrent.futures import ThreadPoolExecutor
from openai import OpenAI, AsyncOpenAI, APIStatusError
from pydantic import BaseModel
from .config import OPENAI_URL, OPENAI_KEY

client = OpenAI(api_key=OPENAI_KEY, base_url=OPENAI_URL, timeout=20)
aclient = AsyncOpenAI(api_key=OPENAI_KEY, base_url=OPENAI_URL, timeout=20)
MODEL = "gpt-4o-mini"
TOOLS = [
    {"type": "function", "function": {"name": "get_weather", "parameters": {"type": "object", "properties": {"city": {"type": "string"}}}}},
    {"type": "function", "function": {"name": "add", "parameters": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}}}},
]


class Verdict(BaseModel):
    label: str
    score: int


def get_weather(city: str) -> str:
    return f"sunny in {city}"


def add(a: int, b: int) -> int:
    return a + b


def run_tool(name: str, arguments: str) -> str:
    args = json.loads(arguments)
    return str({"get_weather": get_weather, "add": add}[name](**args))


def ask(prompt: str) -> str:
    r = client.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": prompt}])
    return r.choices[0].message.content


async def aask(prompt: str) -> str:
    r = await aclient.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": prompt}])
    return r.choices[0].message.content


async def astream(prompt: str):
    s = await aclient.chat.completions.create(model=MODEL, stream=True, messages=[{"role": "user", "content": prompt}])
    async for c in s:
        if c.choices and c.choices[0].delta.content:
            yield c.choices[0].delta.content


def stream_sync(prompt: str):
    with client.chat.completions.create(model=MODEL, stream=True, messages=[{"role": "user", "content": prompt}]) as s:
        for c in s:
            if c.choices and c.choices[0].delta.content:
                yield c.choices[0].delta.content


async def tool_loop(prompt: str) -> str:
    msgs = [{"role": "user", "content": prompt}]
    while True:
        r = await aclient.chat.completions.create(model=MODEL, messages=msgs, tools=TOOLS)
        m = r.choices[0].message
        if not m.tool_calls:
            return m.content
        msgs.append(m.model_dump(exclude_none=True))
        for c in m.tool_calls:
            msgs.append({"role": "tool", "tool_call_id": c.id, "content": run_tool(c.function.name, c.function.arguments)})


async def stream_tool_loop(prompt: str):
    msgs = [{"role": "user", "content": prompt}]
    while True:
        calls = {}
        s = await aclient.chat.completions.create(model=MODEL, messages=msgs, tools=TOOLS, stream=True)
        async for c in s:
            d = c.choices[0].delta
            for t in d.tool_calls or []:
                e = calls.setdefault(t.index, {"id": t.id, "name": t.function.name, "args": ""})
                e["args"] += t.function.arguments or ""
            if d.content:
                yield d.content
        if not calls:
            return
        msgs.append({"role": "assistant", "content": None, "tool_calls": [
            {"id": e["id"], "type": "function", "function": {"name": e["name"], "arguments": e["args"]}} for e in calls.values()]})
        for e in calls.values():
            msgs.append({"role": "tool", "tool_call_id": e["id"], "content": run_tool(e["name"], e["args"])})


async def parse(prompt: str) -> Verdict:
    r = await aclient.chat.completions.parse(model=MODEL, messages=[{"role": "user", "content": prompt}], response_format=Verdict)
    return r.choices[0].message.parsed


async def respond(prompt: str) -> str:
    r = await aclient.responses.create(model=MODEL, input=prompt)
    return r.output_text


async def respond_stream(prompt: str) -> str:
    out = ""
    async with aclient.responses.stream(model=MODEL, input=prompt) as s:
        async for e in s:
            if e.type == "response.output_text.delta":
                out += e.delta
    return out


async def embed(prompt: str) -> list[float]:
    r = await aclient.embeddings.create(model="text-embedding-3-small", input=prompt)
    return r.data[0].embedding


async def guarded(prompt: str) -> str:
    try:
        return await aask(prompt)
    except APIStatusError as e:
        return f"handled {e.status_code}"


async def gather(prompts: list[str]) -> list[str]:
    return await asyncio.gather(*(aask(p) for p in prompts))


def pool(prompts: list[str]) -> list[str]:
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(ask, prompts))


async def to_thread(prompt: str) -> str:
    return await asyncio.to_thread(ask, prompt)


async def raw_bytes(prompt: str) -> int:
    n = 0
    async with aclient.chat.completions.with_streaming_response.create(model=MODEL, stream=True, messages=[{"role": "user", "content": prompt}]) as r:
        async for b in r.iter_bytes():
            n += len(b)
    return n


async def fresh_client(prompt: str) -> str:
    async with AsyncOpenAI(api_key=OPENAI_KEY, base_url=OPENAI_URL, timeout=20) as c:
        r = await c.chat.completions.create(model=MODEL, messages=[{"role": "user", "content": prompt}])
        return r.choices[0].message.content
