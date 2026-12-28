from elasticsearch import Elasticsearch


class ArticleIndex:
    name = "articles"

    def __init__(self):
        self.client = Elasticsearch("http://search.test:9200")

    def search(self, words: str) -> list[dict]:
        found = self.client.search(index=self.name, query={"match": {"body": words}})
        return [hit["_source"] for hit in found["hits"]["hits"]]

    def fetch(self, slug: str) -> dict:
        return self.client.get(index=self.name, id=slug)["_source"]
