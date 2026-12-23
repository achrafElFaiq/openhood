import json

from openai import AsyncOpenAI

from ops.mcp_sessions import tickets_session
from ops.remote import as_function, describe_tools, run_remote
from ops.toolbox import toolbox

llm = AsyncOpenAI(api_key="test-key")
MAX_TURNS = 6


async def dispatch(session, name: str, arguments: dict) -> str:
    if name in toolbox:
        return toolbox.call_tool(name, arguments)
    return await run_remote(session, name, arguments)


async def answer(question: str) -> str:
    messages = [{"role": "user", "content": question}]
    async with tickets_session() as session:
        tools = await describe_tools(session)
        tools += [as_function(name, None, {"type": "object"}) for name in toolbox.list_tools()]
        for _ in range(MAX_TURNS):
            completion = await llm.chat.completions.create(model="gpt-4o", messages=messages, tools=tools)
            message = completion.choices[0].message
            if not message.tool_calls:
                return message.content
            messages.append(message.model_dump(exclude_none=True))
            for call in message.tool_calls:
                output = await dispatch(session, call.function.name, json.loads(call.function.arguments))
                messages.append({"role": "tool", "tool_call_id": call.id, "content": output})
    return "I could not finish in time."
