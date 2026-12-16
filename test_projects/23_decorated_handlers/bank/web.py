from fastapi import FastAPI

from bank import accounts, transfers

app = FastAPI(title="Bank")
app.include_router(accounts.router)
app.include_router(transfers.router, prefix="/transfers")
