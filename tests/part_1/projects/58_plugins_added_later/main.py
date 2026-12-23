from fastapi import APIRouter, FastAPI, HTTPException
from openhood import openhood

import plugins

app = FastAPI(title="Notebook")
extensions = APIRouter(prefix="/ext", tags=["extensions"])
app.include_router(extensions)


@app.on_event("startup")
async def core_plugins():
    app.add_api_route("/search", plugins.search)


@app.post("/plugins/{name}")
def enable(name: str):
    """Enable a plugin while the app runs."""
    if name == "export":
        extensions.add_api_route("/export", plugins.export, methods=["GET"])
    elif name == "sync":
        app.include_router(plugins.sync_router, prefix="/sync")
    else:
        raise HTTPException(404)
    return {"enabled": name}


@app.delete("/plugins/{name}")
def disable(name: str):
    app.router.routes[:] = [r for r in app.router.routes if getattr(r, "path", "") != f"/{name}"]
    return {"disabled": name}


openhood(app)
