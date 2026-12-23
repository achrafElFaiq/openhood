from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Vault", openapi_url=None)
partners = FastAPI(title="Vault for partners", docs_url=None)
app.mount("/partners", partners)


@app.get("/keys/{key}")
def read_key(key: str):
    return "***"


@partners.get("/keys")
def partner_keys():
    return []


@partners.get("/docs")
def partner_docs():
    return "Ask us."


openhood(app)
