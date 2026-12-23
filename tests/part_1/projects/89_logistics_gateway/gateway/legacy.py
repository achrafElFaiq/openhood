from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


async def track(request: Request):
    return JSONResponse({"ref": request.path_params["ref"]})


async def everything(request: Request):
    """Whatever the old clients still ask."""
    return JSONResponse({}, 410)


legacy = Starlette(routes=[Route("/track/{ref}", track, methods=["GET", "POST"]), Route("/{rest:path}", everything, methods=["PUT"])])
