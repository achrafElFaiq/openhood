from fastapi import Request
from fastapi.responses import JSONResponse


class WalletError(Exception):
    status = 400


class AccountNotFound(WalletError):
    status = 404


class AccountLocked(WalletError):
    status = 423


class InsufficientFunds(WalletError):
    def __init__(self, balance: int, asked: int):
        self.balance = balance
        self.asked = asked

    def missing(self) -> int:
        return self.asked - self.balance


def body(error: Exception) -> dict:
    return {"error": type(error).__name__, "detail": str(error)}


async def wallet_error(request: Request, error: WalletError) -> JSONResponse:
    return JSONResponse(body(error), status_code=error.status)


def account_missing(request: Request, error: AccountNotFound) -> JSONResponse:
    return JSONResponse({**body(error), "path": request.url.path}, status_code=404)
