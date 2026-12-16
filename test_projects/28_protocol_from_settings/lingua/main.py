from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from lingua.config import Settings, get_settings
from lingua.ports import Store, Translator
from lingua.service import TranslationService
from lingua.storage import open_store
from lingua.translators import build_translator

app = FastAPI(title="Lingua")

Config = Annotated[Settings, Depends(get_settings)]


class TranslationRequest(BaseModel):
    text: str
    target: str = "fr"


def get_translator(settings: Config) -> Translator:
    return build_translator(settings)


def get_store(settings: Config) -> Store:
    return open_store(settings.store, settings.bucket)


@app.post("/translations")
async def translate(
    body: TranslationRequest,
    translator: Annotated[Translator, Depends(get_translator)],
    store: Annotated[Store, Depends(get_store)],
):
    return await TranslationService(translator, store).run(body.text, body.target)


@app.get("/translations/{target}/{digest}")
def read_translation(target: str, digest: str, store: Annotated[Store, Depends(get_store)]):
    text = store.load(f"{target}/{digest}")
    if text is None:
        raise HTTPException(404)
    return {"text": text}


@app.get("/engine")
def current_engine(settings: Config):
    return {"engine": settings.engine, "store": settings.store}
