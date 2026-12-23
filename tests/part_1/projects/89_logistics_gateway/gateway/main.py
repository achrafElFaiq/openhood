from fastapi import FastAPI
from openhood import openhood
from starlette.responses import JSONResponse

from gateway import endpoints  # noqa: F401
from gateway.legacy import legacy
from gateway.registry import ENDPOINTS

app = FastAPI(title="Logistics gateway", redoc_url=None)
for e in ENDPOINTS:
    app.add_api_route(e.path, e.function, methods=list(e.methods), **e.options)
app.mount("/legacy", legacy)


@app.exception_handler(KeyError)
async def missing(request, error):
    return JSONResponse({"missing": str(error)}, 404)


async def robots(request):
    return JSONResponse("")


app.add_route("/robots.txt", robots)


openhood(app)
