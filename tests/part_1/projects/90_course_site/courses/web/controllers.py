"""Controllers in classes, routes given by a decorator on methods."""
from fastapi import APIRouter


def action(method, path, **options):
    def mark(function):
        function.action = (method, path, options)
        return function

    return mark


class Controller:
    prefix = ""

    def build(self) -> APIRouter:
        router = APIRouter(prefix=self.prefix, tags=[type(self).__name__])
        for name in sorted(dir(self)):
            member = getattr(self, name)
            if hasattr(member, "action"):
                method, path, options = member.action
                router.add_api_route(path, member, methods=[method], **options)
        return router

    @action("GET", "/count")
    def count(self):
        """How many there are."""
        return 0
