import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware import Middleware

from wallet import accounts, transfers
from wallet.errors import AccountNotFound, InsufficientFunds, WalletError, account_missing, wallet_error
from wallet.middleware import RequestLog, SecurityHeaders

app = FastAPI(
    title="Wallet",
    middleware=[
        Middleware(CORSMiddleware, allow_origins=["http://localhost:3000"]),
        Middleware(SecurityHeaders, policy="default-src 'none'"),
    ],
    exception_handlers={WalletError: wallet_error},
)
app.add_middleware(RequestLog, service="wallet")
app.add_exception_handler(AccountNotFound, account_missing)


@app.middleware("http")
async def timing(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["x-elapsed"] = elapsed(started)
    return response


def elapsed(started: float) -> str:
    return f"{time.perf_counter() - started:.4f}"


@app.exception_handler(InsufficientFunds)
async def not_enough_money(request: Request, error: InsufficientFunds):
    return JSONResponse({"error": "insufficient_funds", "missing": error.missing()}, status_code=402)


app.include_router(accounts.router)
app.include_router(transfers.router)
