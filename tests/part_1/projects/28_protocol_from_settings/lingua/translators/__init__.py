from lingua.config import Settings
from lingua.ports import Translator

from .deepl import DeeplTranslator
from .glossary import GlossaryTranslator
from .llm import LlmTranslator


def build_translator(settings: Settings) -> Translator:
    match settings.engine:
        case "deepl":
            return DeeplTranslator(settings.deepl_key)
        case "openai":
            return LlmTranslator(settings.openai_key)
        case _:
            return GlossaryTranslator()
