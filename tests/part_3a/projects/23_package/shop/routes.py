import builtins

from fastapi import APIRouter, FastAPI
from shop.stock.books import find, leaf
from truth import ran

router, second_app = APIRouter(), FastAPI()


@router.get("/router/{name}")
async def of_a_router(name: str):
    me = ran("of_a_router", name, file="shop/routes.py")
    return [leaf(me), find(me)]


@second_app.get("/book/{name}")
def of_a_mounted_app(name: str):
    return find(ran("of_a_mounted_app", name, file="shop/routes.py"))


@router.get("/import/{name}")
def imports(name: str):
    builtins.CALLER_OF_THE_IMPORT = ran("imports", name, file="shop/routes.py")
    from shop.late import VALUE
    return VALUE
