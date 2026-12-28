from hashlib import sha256

from lingua.ports import Store, Translator


def cache_key(text: str, target: str) -> str:
    return f"{target}/{sha256(text.encode()).hexdigest()}"


class TranslationService:
    def __init__(self, translator: Translator, store: Store):
        self.translator = translator
        self.store = store

    async def run(self, text: str, target: str) -> dict:
        key = cache_key(text, target)
        known = self.store.load(key)
        if known is not None:
            return {"id": key, "text": known, "cached": True}
        result = await self.translator.translate(text, target)
        self.store.save(key, result)
        return {"id": key, "text": result, "cached": False}
