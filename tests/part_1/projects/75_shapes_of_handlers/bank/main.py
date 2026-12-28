import asyncio
import functools

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from openhood import openhood

from bank.teller import Balance, Converter, NightTeller, Teller
from bank.wrappers import anonymous, audited, retried

app = FastAPI(title="Bank")
app.include_router(Teller("lille").router)
app.include_router(NightTeller("metz").router)
app.get("/branches")(Teller.branches)
app.get("/rates")(Teller.rates)
app.get("/convert")(Converter(1.1))
app.get("/balance/{account}")(Balance)


@app.get("/audit/{account}")
@audited
async def account_audit(account: str, year: int = 2026):
    """Checked by the audit team."""
    return account


@app.post("/transfer")
@retried(times=3)
@retried(times=2)
def transfer(cents: int):
    return cents


@app.get("/lost")
@anonymous
def lost(amount):
    """Its name is lost."""
    return amount


def pay(currency: str, cents: int, note: str = ""):
    """Pay in one currency."""
    return cents


app.post("/pay/eur")(functools.partial(pay, "EUR"))
app.post("/pay/usd")(functools.partial(functools.partial(pay, "USD"), note="usd"))


@app.get("/ticker")
async def ticker():
    async def lines():
        for n in range(3):
            yield f"{n}\n"
            await asyncio.sleep(0)

    return StreamingResponse(lines())


@app.get("/rows")
def rows(count: int = 2):
    for n in range(count):
        yield {"row": n}


@app.get("/events")
async def events() -> dict:
    return {}


openhood(app)
