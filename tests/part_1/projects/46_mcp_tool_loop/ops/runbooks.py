from mcp.server.fastmcp import FastMCP

server = FastMCP("runbooks")

STEPS = {"database": "Check the replicas, then fail over.", "queue": "Scale the consumers."}


@server.tool()
def runbook(service: str) -> str:
    """Steps to follow when a service is down."""
    return STEPS.get(service, "Call the person on duty.")


async def preview(service: str) -> list:
    return await server.call_tool("runbook", {"service": service})
