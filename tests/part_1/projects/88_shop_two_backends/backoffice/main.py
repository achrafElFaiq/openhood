from fastapi import APIRouter, Body, Depends, FastAPI
from openhood import openhood

from common.auth import Admin, me
from common.models import Product


class Resource:
    """Routes of one kind of thing."""

    def __init__(self, name, model):
        self.router = APIRouter(prefix=f"/{name}", tags=[name])
        self.name = name

        def create(item: model, admin: Admin):  # type: ignore[valid-type]
            return item

        self.router.post("", summary=f"New {name}")(create)
        self.router.get("")(self.index)
        self.router.delete("/{key}")(self.remove)

    def index(self, offset: int = 0):
        return []

    def remove(self, key: int, admin: Admin):
        """Remove one."""
        return key


admin = FastAPI(title="Back office", dependencies=[Depends(me)])
for name, model in {"products": Product, "coupons": dict[str, int]}.items():
    admin.include_router(Resource(name, model).router)


@admin.post("/reindex")
def reindex(full: bool = Body(False, embed=True)):
    return full


openhood(admin)
