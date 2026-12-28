import sqlite3

from wallet.errors import AccountLocked, AccountNotFound

db = sqlite3.connect(":memory:", check_same_thread=False)
db.execute("create table accounts (id text primary key, balance integer, locked integer default 0)")


def balance_of(account_id: str) -> int:
    row = db.execute("select balance, locked from accounts where id = ?", (account_id,)).fetchone()
    if row is None:
        raise AccountNotFound(account_id)
    return row[0]


def check_open(account_id: str) -> None:
    row = db.execute("select locked from accounts where id = ?", (account_id,)).fetchone()
    if row and row[0]:
        raise AccountLocked(account_id)


def change(account_id: str, amount: int) -> None:
    db.execute("update accounts set balance = balance + ? where id = ?", (amount, account_id))
    db.commit()


def open_account(account_id: str) -> None:
    db.execute("insert or ignore into accounts (id, balance) values (?, 0)", (account_id,))
    db.commit()
