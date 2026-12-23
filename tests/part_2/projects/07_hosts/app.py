from fastapi import FastAPI
from openhood import openhood

app = FastAPI()
api = FastAPI()
tenants = FastAPI()


@app.get("/books/{n}")
def main_book(n: int):
    return "main"


@api.get("/books/{n}")
def api_book(n: int):
    return "api"


@tenants.get("/pages/{n}")
def page(n: int):
    return "tenant"


@app.get("/last/request")
def last():
    return "last"


app.router.host("api.example.org", api)
app.host("{tenant}.example.net", tenants)
app.router.routes.insert(0, app.router.routes.pop(-2))  # the api host is looked at first
openhood(app)
