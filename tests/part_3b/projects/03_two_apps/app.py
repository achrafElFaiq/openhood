"""Two apps of one project, each with its own dashboard. `python both.py` runs them in one process."""
import os
from pathlib import Path

from fastapi import FastAPI
from openhood import openhood

HERE = Path(__file__).parent
shop, admin = FastAPI(), FastAPI()


def twice(n):
    return n * 2


@shop.get("/shop/{n}")
def buy(n: int):
    return twice(n)


@admin.get("/admin/{n}")
def manage(n: int):
    return twice(n)


openhood(shop, port=int(os.environ["DASHBOARD_PORT"]), root=HERE)
openhood(admin, port=int(os.environ["ADMIN_DASHBOARD_PORT"]), root=HERE)
