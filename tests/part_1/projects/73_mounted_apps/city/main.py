from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.staticfiles import StaticFiles
from openhood import openhood
from starlette.responses import PlainTextResponse

from city.old import old
from city.parks import parks
from city.trees import trees

app = FastAPI(title="City")
STATIC = Path(__file__).parent / "static"


async def metrics(scope, receive, send):
    await PlainTextResponse("up 1")(scope, receive, send)


@app.get("/")
def home():
    return "city"


assets = APIRouter(prefix="/assets")
assets.mount("/garden", trees)
app.include_router(assets)
app.include_router(assets, prefix="/v2")
app.mount("/parks", parks)
app.mount("/districts/{district}/parks", parks)
app.mount("/transport", old)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.mount("/metrics", metrics)
app.frontend("/site", directory=STATIC)
openhood(app)
