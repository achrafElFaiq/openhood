import re

from langchain_core.runnables import RunnableLambda


def strip_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", " ", text)


def collapse_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


cleaner = RunnableLambda(strip_tags) | collapse_spaces


def clean(text: str) -> str:
    return cleaner.invoke(text)
