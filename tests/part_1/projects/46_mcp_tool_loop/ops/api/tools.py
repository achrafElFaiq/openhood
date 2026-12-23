from typing import Any

from fastapi import APIRouter, Body, HTTPException

from ops import mcp_sessions, runbooks
from ops.remote import describe_tools, run_remote
from ops.toolbox import toolbox

router = APIRouter()


@router.get("/remote")
async def remote_tools():
    async with mcp_sessions.tickets_session() as session:
        return await describe_tools(session)


@router.post("/remote/{name}")
async def call_remote(name: str, arguments: dict[str, Any] = Body(default={})):
    async with mcp_sessions.tickets_session() as session:
        return {"output": await run_remote(session, name, arguments)}


@router.get("/local")
def local_tools():
    return toolbox.list_tools()


@router.post("/local/{name}")
def call_local(name: str, arguments: dict[str, Any] = Body(default={})):
    if name not in toolbox:
        raise HTTPException(404, "unknown tool")
    return {"output": toolbox.call_tool(name, arguments)}


@router.get("/logs")
async def show_log(path: str):
    return {"text": await mcp_sessions.read_log(path)}


@router.get("/runbooks/{service}", response_model=None)
async def show_runbook(service: str):
    return {"steps": str(await runbooks.preview(service))}
