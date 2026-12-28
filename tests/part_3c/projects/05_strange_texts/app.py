"""Names made of HTML, quotes, emoji, Arabic and very long texts: title, summary, paths, returned keys, errors."""
from fastapi import FastAPI
from openhood import openhood

BOLD = "<b>bold</b>"
SCRIPT = "<script>window.attacked = true</script>"
IMAGE = "<img src=x onerror='window.attacked = true'>"
ARABIC = "مرحبا بالعالم"
QUOTES = "it's \"quoted\" & done"
LONG_TITLE = f"{BOLD}{SCRIPT}{IMAGE} {QUOTES} 🍎 {ARABIC} ".ljust(300, "t")
LONG_PATH = "/long/".ljust(300, "p")

app = FastAPI(title=LONG_TITLE, version="1<2", summary=SCRIPT + " & 🍎", description="d" * 10_000)
openhood(app)


@app.get("/<b>bold</b>")
def bold():
    return {}


@app.get("/key/bold")
def key_bold():
    return {"name": "x", BOLD: 1}


@app.get("/key/image")
def key_image():
    return {"name": "x", IMAGE: 1}


@app.get("/key/dot")
def key_dot():
    return {"name": "x", "a.b": 1}


@app.get("/key/words")
def key_words():
    return {"name": "x", "two words": 1}


@app.get("/🍎/" + ARABIC)
def fruit():
    return {"🍎": ARABIC}


@app.get(LONG_PATH)
def long():
    return {}


@app.get('/"quotes"&\'more\'')
def quotes():
    raise ValueError(SCRIPT)


@app.get("/été")
def été():
    raise مشكلة(IMAGE)


class مشكلة(Exception):
    pass
