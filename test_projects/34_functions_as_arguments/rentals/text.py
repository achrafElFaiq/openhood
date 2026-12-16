from functools import reduce


def strip_spaces(text: str) -> str:
    return " ".join(text.split())


def capitalise(text: str) -> str:
    return text[:1].upper() + text[1:]


def shorten(text: str, size: int) -> str:
    return text[:size]


def compose(*steps):
    def run(value: str) -> str:
        return reduce(lambda result, step: step(result), steps, value)

    return run


clean_title = compose(strip_spaces, capitalise, lambda text: shorten(text, 80))
