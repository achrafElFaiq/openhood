import os, psycopg
from fastapi import FastAPI
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool
from openhood import openhood
PG=int(os.environ["PG_PORT"]); DSN=f"host=127.0.0.1 port={PG} user=shop dbname=postgres"
mk=lambda **k: create_engine(f"postgresql+psycopg://shop@127.0.0.1:{PG}/postgres", poolclass=NullPool, **k)
eng=mk(); eng_creator=mk(creator=lambda: psycopg.connect(DSN))
app=FastAPI(); openhood(app, port=int(os.environ["OH_PORT"]))
def q_engine():
    with eng.connect() as c: return c.execute(text("SELECT 7")).scalar()
def q_creator():
    with eng_creator.connect() as c: return c.execute(text("SELECT 7")).scalar()
def q_driver():
    with eng.connect() as c: return c.exec_driver_sql("SELECT 7").scalar()
def q_raw():
    c = eng.raw_connection()
    cur = c.cursor()
    cur.execute("SELECT 7")
    r = cur.fetchone()[0]
    c.close()
    return r
def q_direct():
    c = psycopg.connect(DSN)
    cur = c.cursor()
    cur.execute("SELECT 7")
    r = cur.fetchone()[0]
    c.close()
    return r
for f in (q_engine,q_creator,q_driver,q_raw,q_direct): app.get("/"+f.__name__)(f)
@app.get("/many/none/{n}")
def none(n:int): return n
