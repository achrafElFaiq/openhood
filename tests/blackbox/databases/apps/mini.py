import os
from contextlib import asynccontextmanager
import psycopg, redis, redis.asyncio as aredis
from fastapi import FastAPI
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
from openhood import openhood
PG, RD = int(os.environ["PG_PORT"]), int(os.environ["RD_PORT"])
DSN = f"host=127.0.0.1 port={PG} user=shop dbname=postgres"
URL = f"postgresql+psycopg://shop@127.0.0.1:{PG}/postgres"
PW = "r3dis-pass-word"
pool_start, pool_run, pool_none = create_engine(URL), create_engine(URL), create_engine(URL, poolclass=NullPool)
ar_start, ar_run = (aredis.Redis(host="127.0.0.1", port=RD, password=PW) for _ in range(2))
sr_start, sr_run = (redis.Redis(host="127.0.0.1", port=RD, password=PW) for _ in range(2))
keep = {}
@asynccontextmanager
async def lifespan(app):
    with pool_start.connect() as c: c.execute(text("SELECT 'start'"))
    keep["start"] = psycopg.connect(DSN, autocommit=True)
    keep["astart"] = await psycopg.AsyncConnection.connect(DSN, autocommit=True)
    await ar_start.ping(); sr_start.ping()
    yield
    await keep["astart"].close(); await ar_start.aclose(); await ar_run.aclose()
app = FastAPI(lifespan=lifespan)
openhood(app, port=int(os.environ["OH_PORT"]))
def sa(engine):
    with engine.connect() as c:
        return c.execute(text("SELECT 7")).scalar()
@app.get("/sa/start")
def sa_start(): return sa(pool_start)
@app.get("/sa/run")
def sa_run(): return sa(pool_run)
@app.get("/sa/nullpool")
def sa_nullpool(): return sa(pool_none)
@app.get("/sa/async-handler")
async def sa_async(): return sa(pool_none)
def sync_q(c):
    return c.execute("SELECT 7").fetchone()[0]
async def async_q(c):
    cur = await c.execute("SELECT 7")
    return (await cur.fetchone())[0]
@app.get("/pg/start")
def pg_start(): return sync_q(keep["start"])
@app.get("/pg/run")
def pg_run():
    c = keep.get("run") or keep.setdefault("run", psycopg.connect(DSN, autocommit=True))
    return sync_q(c)
@app.get("/pg/astart")
async def pg_astart(): return await async_q(keep["astart"])
def rget(r):
    return (r.get("x") or b"").decode()
async def arget(r):
    return (await r.get("x") or b"").decode()
@app.get("/rd/start")
def rd_start(): return rget(sr_start)
@app.get("/rd/run")
def rd_run(): return rget(sr_run)
@app.get("/rd/astart")
async def rd_astart(): return await arget(ar_start)
@app.get("/rd/arun")
async def rd_arun(): return await arget(ar_run)
@app.get("/many/none/{n}")
async def none(n: int): return n
def open_sync():
    return psycopg.connect(DSN)
async def open_async():
    return await psycopg.AsyncConnection.connect(DSN)
def refused_sync():
    return psycopg.connect("host=127.0.0.1 port=20199 user=shop", connect_timeout=3)
async def refused_async():
    return await psycopg.AsyncConnection.connect("host=127.0.0.1 port=20199 user=shop", connect_timeout=3)
@app.get("/pg/open")
def pg_open(): open_sync().close(); return 1
@app.get("/pg/aopen")
async def pg_aopen(): await (await open_async()).close(); return 1
@app.get("/pg/refused")
def pg_refused():
    try: refused_sync()
    except psycopg.OperationalError: return "refused"
@app.get("/pg/arefused")
async def pg_arefused():
    try: await refused_async()
    except psycopg.OperationalError: return "refused"
