from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from openhood import openhood

app = FastAPI(title="Handbook", docs_url="/help/try", redoc_url="/help/read", openapi_url="/help/schema.json", swagger_ui_oauth2_redirect_url="/help/back")


@app.get("/docs", response_class=HTMLResponse)
def docs(page: int = 1):
    """The team's own documentation page."""
    return "<h1>Docs</h1>"


@app.get("/redoc", include_in_schema=False)
def redoc():
    return "ours"


@app.get("/openapi.json")
def openapi():
    return {"old": True}


@app.get("/help")
def help_index():
    return []


openhood(app)
