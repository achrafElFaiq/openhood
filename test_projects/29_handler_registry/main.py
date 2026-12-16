import events  # noqa: F401
import exporters
from fastapi import FastAPI, HTTPException, Response
from ledger import ENTRIES
from pydantic import BaseModel
from registry import EVENTS, dispatch

app = FastAPI(title="Billing webhooks")


class Event(BaseModel):
    type: str
    data: dict = {}


class Command(BaseModel):
    name: str
    amount: int = 0


@app.post("/webhooks/payments")
async def receive(event: Event):
    if event.type not in EVENTS:
        return {"status": "ignored"}
    return {"status": "handled", "result": await dispatch(event.type, event.data)}


@app.get("/webhooks/types")
def list_types():
    return sorted(EVENTS)


@app.get("/exports/{kind}")
def export(kind: str):
    try:
        media_type, render = exporters.FORMATS[kind]
    except KeyError:
        raise HTTPException(404, f"no export called {kind}")
    return Response(render(ENTRIES), media_type=media_type)


def credit(amount: int) -> int:
    ENTRIES.append({"kind": "credit", "amount": amount})
    return balance()


def debit(amount: int) -> int:
    ENTRIES.append({"kind": "debit", "amount": -amount})
    return balance()


def balance(_: int = 0) -> int:
    return sum(entry["amount"] for entry in ENTRIES)


COMMANDS = {"credit": credit, "debit": debit, "balance": balance}


@app.post("/commands")
def run_command(command: Command):
    action = COMMANDS.get(command.name)
    if action is None:
        raise HTTPException(400, f"unknown command, use one of {', '.join(COMMANDS)}")
    return {"balance": action(command.amount)}
