from fastapi import FastAPI
from openhood import openhood

app = FastAPI()
openhood(app)


def give_number():
    async def number(n: int):
        return n

    return number


@app.post("/add/{first}/{last}")
async def add(first: int, last: int):
    for k in range(first, last + 1):
        app.add_api_route(f"/route-{k}/{{n}}", give_number())


@app.get("/last/request")
def last():
    return "last"
