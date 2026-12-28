from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import PlainTextResponse
from openhood import openhood
from starlette.convertors import StringConvertor, register_url_convertor


class Color(StringConvertor):
    regex = "red|green"


register_url_convertor("color", Color())
app = FastAPI()
router = APIRouter(prefix="/in")
part = FastAPI()


@app.get("/users/me")
def me():
    return "me"


@app.api_route("/users/{n}", methods=["GET", "POST"])
def user(n: str):
    return n


@app.get("/pages/{n:int}")
def page_by_number(n: int):
    return n


@app.get("/pages/{name}")
def page_by_name(name: str):
    return name


@app.get("/pages/{rest:path}")
def page_by_path(rest: str):
    return rest


@app.delete("/mix/fixed")
def delete_fixed():
    return "deleted"


@app.get("/mix/{n}")
def mix(n: str):
    return n


@app.get("/twice/{n}")
def first(n: int):
    return "first"


@app.get("/twice/{n}")
def second(n: int):
    return "second"


@app.get("/color/{name:color}")
def color(name: str):
    return name


@router.get("/users/{n}")
def router_user(n: str):
    return n


@router.get("/users/me")
def never_reached():
    return "me"


@app.get("/part/{n}")
def before_part(n: int):
    return "main"


@part.put("/{n}")
def part_put(n: int):
    return "part"


@app.get("/slash/{n}/")
def slash(n: int):
    return n


@app.middleware("http")
async def refuse(request: Request, call_next):
    if "x-refuse" in request.headers:
        return PlainTextResponse("no", 401)
    return await call_next(request)


@app.get("/last/request")
def last():
    return "last"


app.include_router(router)
app.mount("/part", part)
openhood(app)
