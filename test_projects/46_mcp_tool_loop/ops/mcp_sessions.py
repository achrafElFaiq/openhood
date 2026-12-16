import os
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

MCP_URL = os.getenv("TICKETS_MCP_URL", "http://tickets.test/mcp")


@asynccontextmanager
async def tickets_session():
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


def files_server() -> StdioServerParameters:
    return StdioServerParameters(command="npx", args=["-y", "@modelcontextprotocol/server-filesystem", "/srv/logs"])


async def read_log(path: str) -> str:
    async with stdio_client(files_server()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("read_file", {"path": path})
    return text_of(result)


def text_of(result) -> str:
    return "\n".join(block.text for block in result.content if block.type == "text")
