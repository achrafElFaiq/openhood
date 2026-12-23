from helpdesk.services.search import ArticleIndex

from .base import Controller


class ArticleController(Controller):
    prefix = "/articles"
    index = ArticleIndex()

    def register(self):
        self.router.get("/search")(self.search)
        self.router.get("/{slug}")(self.read)

    def search(self, q: str, page: int = 1):
        return self.paginate(self.index.search(q), page)

    def read(self, slug: str):
        return self.index.fetch(slug)
