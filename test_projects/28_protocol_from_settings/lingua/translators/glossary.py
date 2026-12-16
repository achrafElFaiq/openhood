WORDS = {"fr": {"hello": "bonjour", "cat": "chat"}, "es": {"hello": "hola", "cat": "gato"}}


class GlossaryTranslator:
    async def translate(self, text: str, target: str) -> str:
        words = WORDS.get(target, {})
        return " ".join(words.get(word, word) for word in text.lower().split())
