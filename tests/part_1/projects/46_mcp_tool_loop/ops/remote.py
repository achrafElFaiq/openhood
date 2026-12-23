from mcp import ClientSession

from ops.mcp_sessions import text_of


async def describe_tools(session: ClientSession) -> list[dict]:
    listing = await session.list_tools()
    return [as_function(tool.name, tool.description, tool.inputSchema) for tool in listing.tools]


def as_function(name: str, description: str | None, schema: dict) -> dict:
    return {"type": "function", "function": {"name": name, "description": description or "", "parameters": schema}}


async def run_remote(session: ClientSession, name: str, arguments: dict) -> str:
    return text_of(await session.call_tool(name, arguments))
