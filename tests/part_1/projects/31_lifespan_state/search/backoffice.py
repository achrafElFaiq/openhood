from fastapi import FastAPI, Request

from search.index import InvertedIndex, load_index

app = FastAPI(title="Search back office")


class SynonymTable:
    def __init__(self):
        self.pairs: dict[str, str] = {}

    def add(self, word: str, synonym: str) -> None:
        self.pairs[word] = synonym


@app.on_event("startup")
async def prepare() -> None:
    app.state.synonyms = SynonymTable()
    fill_index()


def fill_index() -> None:
    app.state.index = load_index()


@app.on_event("shutdown")
def report() -> None:
    print("changes", len(app.state.synonyms.pairs))


@app.put("/synonyms/{word}")
async def set_synonym(word: str, synonym: str, request: Request):
    request.app.state.synonyms.add(word, synonym)
    return {word: synonym}


@app.put("/products/{sku}")
async def put_product(sku: str, name: str):
    index: InvertedIndex = app.state.index
    index.add(sku, name)
    return index.stats()


@app.post("/rebuild")
def rebuild():
    fill_index()
    return {"status": "rebuilt"}
