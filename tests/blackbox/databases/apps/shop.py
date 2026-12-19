import asyncio, os, uuid, datetime as dt
from contextlib import asynccontextmanager
from decimal import Decimal
import psycopg, redis, redis.asyncio as aredis
from psycopg.rows import dict_row
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import ForeignKey, create_engine, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker
from openhood import openhood

PG, RD = int(os.environ["PG_PORT"]), int(os.environ["RD_PORT"])
DSN = f"host=127.0.0.1 port={PG} user=shop dbname=postgres"
RPW = "r3dis-pass-word"

class Base(DeclarativeBase): pass
class Author(Base):
    __tablename__ = "author"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    books: Mapped[list["Book"]] = relationship(back_populates="author")
class Book(Base):
    __tablename__ = "book"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]
    author_id: Mapped[int] = mapped_column(ForeignKey("author.id"))
    author: Mapped[Author] = relationship(back_populates="books")

engine = create_engine(f"postgresql+psycopg://shop@127.0.0.1:{PG}/postgres", pool_size=5, max_overflow=30)
SessionLocal = sessionmaker(engine)
rsync = redis.Redis(host="127.0.0.1", port=RD, password=RPW, decode_responses=True)
rasync = aredis.Redis(host="127.0.0.1", port=RD, password=RPW, decode_responses=True)

@asynccontextmanager
async def lifespan(app):
    with psycopg.connect(DSN, autocommit=True) as c:
        c.execute("DROP TABLE IF EXISTS book, author, item, vals")
        c.execute("CREATE TABLE item (id int primary key, name text, price numeric(10,2))")
        c.execute("INSERT INTO item SELECT g, 'item-' || g, g * 1.25 FROM generate_series(1, 200) g")
        c.execute("CREATE TABLE vals (n numeric, at timestamptz, day date, u uuid, b bytea, j jsonb, arr int[], nothing text, big bigint, f float8)")
        c.execute("INSERT INTO vals VALUES (12.30, '2026-01-02 03:04:05+00', '2026-01-02', '00000000-0000-0000-0000-00000000002a', '\\x00ff', '{\"a\": [1, null]}', '{1,2,3}', null, 9007199254740993, 'NaN')")
    Base.metadata.create_all(engine)
    with SessionLocal() as s:
        s.add_all([Author(id=a, name=f"author-{a}", books=[Book(id=a * 10 + b, title=f"book-{a}-{b}") for b in range(3)]) for a in range(1, 5)]); s.commit()
    app.state.aconn = await psycopg.AsyncConnection.connect(DSN, autocommit=True, row_factory=dict_row)
    await rasync.ping()
    yield
    await app.state.aconn.close(); await rasync.aclose()

app = FastAPI(lifespan=lifespan)
openhood(app, port=int(os.environ["OH_PORT"]))

class Item(BaseModel):
    id: int
    name: str
    price: Decimal

# ---- psycopg
def fetch_item(id: int):
    with psycopg.connect(DSN, row_factory=dict_row) as conn:
        return conn.execute("SELECT id, name, price FROM item WHERE id = %s", (id,)).fetchone()
async def afetch_item(id: int):
    async with await psycopg.AsyncConnection.connect(DSN, row_factory=dict_row) as conn:
        cur = await conn.execute("SELECT id, name, price FROM item WHERE id = %s", (id,))
        return await cur.fetchone()
async def shared_fetch(id: int):
    cur = await app.state.aconn.execute("SELECT id, name, price FROM item WHERE id = %s", (id,))
    return await cur.fetchone()
def insert_item(conn, item: Item):
    conn.execute("INSERT INTO item VALUES (%s, %s, %s)", (item.id, item.name, item.price))

@app.get("/pg/sync/{id}")
def pg_sync(id: int) -> Item | None: return fetch_item(id)
@app.get("/pg/async/{id}")
async def pg_async(id: int) -> Item | None: return await afetch_item(id)
@app.get("/pg/shared/{id}")
async def pg_shared(id: int) -> Item | None: return await shared_fetch(id)
@app.post("/pg/items", status_code=201)
def pg_create(item: Item):
    try:
        with psycopg.connect(DSN) as conn: insert_item(conn, item)
    except psycopg.errors.UniqueViolation as e:
        raise HTTPException(409, "exists") from e
    return item
@app.post("/pg/raw-items")
def pg_create_raw(item: Item):
    with psycopg.connect(DSN) as conn: insert_item(conn, item)
    return item
def half_write(conn, id):
    conn.execute("INSERT INTO item VALUES (%s, 'half', 1)", (id,))
    conn.execute("SELECT 1 / 0")
@app.post("/pg/rollback/{id}")
def pg_rollback(id: int):
    with psycopg.connect(DSN) as conn:
        try:
            with conn.transaction(): half_write(conn, id)
        except psycopg.errors.DivisionByZero: pass
        return {"rows": conn.execute("SELECT count(*) FROM item WHERE id = %s", (id,)).fetchone()[0]}
def read_vals(conn): return conn.execute("SELECT * FROM vals").fetchone()
@app.get("/pg/vals")
def pg_vals():
    with psycopg.connect(DSN, row_factory=dict_row) as conn: row = read_vals(conn)
    return {k: str(v) for k, v in row.items()}
# a cursor / server cursor handed between the project's functions: looking at it must not consume it
def open_cursor(conn): return conn.execute("SELECT id FROM item WHERE id <= 5 ORDER BY id")
def drain(cur): return [r[0] for r in cur]
@app.get("/pg/cursor")
def pg_cursor():
    with psycopg.connect(DSN) as conn:
        cur = open_cursor(conn)
        return drain(cur)
async def aserver_rows(cur):
    async for r in cur: yield r[0]
@app.get("/pg/server-cursor")
async def pg_server_cursor():
    async with await psycopg.AsyncConnection.connect(DSN) as conn:
        async with conn.cursor(name="big") as cur:
            cur.itersize = 40
            await cur.execute("SELECT id FROM item WHERE id <= 100 ORDER BY id")
            return sum([x async for x in aserver_rows(cur)])
def rows_csv(conn):
    with conn.cursor().copy("COPY (SELECT id, name FROM item WHERE id <= 50 ORDER BY id) TO STDOUT") as cp:
        for d in cp: yield bytes(d)
@app.get("/pg/copy")
def pg_copy():
    def gen():
        with psycopg.connect(DSN) as conn: yield from rows_csv(conn)
    return StreamingResponse(gen(), media_type="text/plain")
@app.get("/pg/pipeline")
def pg_pipeline():
    with psycopg.connect(DSN) as conn, conn.pipeline():
        curs = [conn.execute("SELECT %s::int", (i,)) for i in range(5)]
        return [c.fetchone()[0] for c in curs]
@app.get("/pg/down")
def pg_down():
    try: psycopg.connect("host=127.0.0.1 port=20199 user=shop dbname=postgres", connect_timeout=3)
    except psycopg.OperationalError: return {"db": "down"}
@app.get("/pg/gather")
async def pg_gather():
    rows = await asyncio.gather(*(afetch_item(i) for i in (1, 2, 3)))
    return [r["name"] for r in rows]
def audit(msg: str):
    with psycopg.connect(DSN) as c: c.execute("SELECT %s::text", (msg,))
@app.post("/pg/background/{id}")
def pg_background(id: int, bg: BackgroundTasks):
    bg.add_task(audit, f"audit-{id}"); return {"queued": id}

# ---- SQLAlchemy
def get_db():
    with SessionLocal() as s: yield s
def load_author(db: Session, id: int): return db.get(Author, id)
def list_authors(db: Session): return db.scalars(select(Author).order_by(Author.id)).all()
def lazy_result(db: Session): return db.scalars(select(Book.id).order_by(Book.id))
def count_result(res): return len(res.all())
@app.get("/sa/author/{id}")
def sa_author(id: int, db: Session = Depends(get_db)):
    a = load_author(db, id)
    if a is None: raise HTTPException(404, "no author")
    return {"id": a.id, "name": a.name}
def titles(a: Author): return [b.title for b in a.books]
@app.get("/sa/n1")
def sa_n1(db: Session = Depends(get_db)): return {a.name: titles(a) for a in list_authors(db)}
@app.get("/sa/result")
def sa_result(db: Session = Depends(get_db)):
    res = lazy_result(db); return count_result(res)
def expire_then_return(db):
    a = db.get(Author, 1); db.expire(a); return a
@app.get("/sa/expired")
def sa_expired(db: Session = Depends(get_db)):
    expire_then_return(db); return "untouched"
def detached():
    with SessionLocal() as s:
        a = s.get(Author, 1); s.expire(a); s.expunge(a); return a
@app.get("/sa/detached")
def sa_detached():
    a = detached()
    try: return a.name
    except Exception as e: return type(e).__name__
def build_query(db): return db.query(Author).order_by(Author.id)
@app.get("/sa/lazy-query")
def sa_lazy_query(db: Session = Depends(get_db)):
    build_query(db); return "never sent"
def rename(db, id, name):
    db.get(Author, id).name = name; db.commit()
@app.put("/sa/author/{id}")
def sa_rename(id: int, name: str, db: Session = Depends(get_db)):
    rename(db, id, name); return {"ok": True}

# ---- redis
def cache_get(key): return rsync.get(key)
def cache_set(key, v): return rsync.set(key, v, ex=60)
@app.get("/rd/aside/{id}")
def rd_aside(id: int):
    if (v := cache_get(f"item:{id}")) is not None: return {"from": "cache", "name": v}
    row = fetch_item(id); cache_set(f"item:{id}", row["name"]); return {"from": "db", "name": row["name"]}
async def acache(key, v):
    await rasync.set(key, v); return await rasync.get(key)
@app.get("/rd/async/{key}")
async def rd_async(key: str): return await acache(key, "v-" + key)
def new_client(): return redis.Redis(host="127.0.0.1", port=RD, password=RPW, decode_responses=True)
@app.get("/rd/fresh/{key}")
def rd_fresh(key: str):
    with new_client() as r:
        r.set(key, "F-" + key); return r.get(key)
def fill_pipe(p, key): return p.incr(key).incr(key).hset(key + ":h", mapping={"a": 1, "b": "é"}).hgetall(key + ":h")
@app.post("/rd/pipe/{key}")
def rd_pipe(key: str):
    with rsync.pipeline() as p: fill_pipe(p, key); return p.execute()
def lazy_pipe(key):
    p = rsync.pipeline(); p.incr(key); return p
@app.post("/rd/pipe-unsent/{key}")
def rd_pipe_unsent(key: str):
    lazy_pipe(key); return cache_get(key)
def wrong_type(key):
    rsync.hset(key, mapping={"a": 1}); return rsync.get(key)
@app.get("/rd/wrongtype/{key}")
def rd_wrongtype(key: str):
    try: return wrong_type(key)
    except redis.ResponseError as e: return {"error": str(e)}
@app.get("/rd/down")
def rd_down():
    try: redis.Redis(host="127.0.0.1", port=20199, socket_connect_timeout=2).get("x")
    except redis.ConnectionError: return {"redis": "down"}
async def next_message(ps):
    async for m in ps.listen():
        if m["type"] == "message": return m["data"]
@app.get("/rd/pubsub/{ch}")
async def rd_pubsub(ch: str):
    async with rasync.pubsub() as ps:
        await ps.subscribe(ch); await rasync.publish(ch, "hi-" + ch); return await asyncio.wait_for(next_message(ps), 5)

# ---- many at once: every call carries the request's own number
def work_sync(n):
    with psycopg.connect(DSN) as c: a = c.execute("SELECT %s::int, pg_sleep(0.02)", (n,)).fetchone()[0]
    rsync.set(f"many:{n}", n); return a + int(rsync.get(f"many:{n}"))
async def work_async(n):
    async with await psycopg.AsyncConnection.connect(DSN) as c:
        a = (await (await c.execute("SELECT %s::int, pg_sleep(0.02)", (n,))).fetchone())[0]
    await rasync.set(f"many:{n}", n); return a + int(await rasync.get(f"many:{n}"))
def work_sa(db, n): return db.execute(text("SELECT CAST(:n AS int), pg_sleep(0.02)"), {"n": n}).scalar()
@app.get("/many/sync/{n}")
def many_sync(n: int): return work_sync(n)
@app.get("/many/async/{n}")
async def many_async(n: int): return await work_async(n)
@app.get("/many/sa/{n}")
def many_sa(n: int, db: Session = Depends(get_db)): return work_sa(db, n)
@app.get("/many/none/{n}")
async def many_none(n: int):
    await asyncio.sleep(0.03); return n

# ---- trouble
def login(user: str, password: str):
    with psycopg.connect(host="127.0.0.1", port=PG, user=user, dbname="postgres", password=password) as c:
        return c.execute("SELECT current_user").fetchone()[0]
@app.get("/sec/kwarg")
def sec_kwarg(): return login("shop", "pg-KWARG-secret")
def connect_url(url): return psycopg.connect(url)
@app.get("/sec/url")
def sec_url():
    with connect_url(f"postgresql://shop:pg-URL-secret@127.0.0.1:{PG}/postgres") as c: return c.execute("SELECT 1").fetchone()[0]
def killed():
    with psycopg.connect(DSN, autocommit=True) as a, psycopg.connect(DSN, autocommit=True) as b:
        b.execute("SELECT pg_terminate_backend(%s)", (a.info.backend_pid,)); return a.execute("SELECT 1").fetchone()
@app.get("/pg/killed")
def pg_killed(): return killed()
async def slow_query():
    async with await psycopg.AsyncConnection.connect(DSN) as c:
        await c.execute("SET LOCAL statement_timeout = 50"); await c.execute("SELECT pg_sleep(5)")
@app.get("/pg/timeout")
async def pg_timeout():
    try: await slow_query()
    except psycopg.errors.QueryCanceled: raise HTTPException(504, "slow")
def big_rows(conn): return conn.execute("SELECT g, repeat('x', 20) FROM generate_series(1, 50000) g").fetchall()
@app.get("/pg/big")
def pg_big():
    with psycopg.connect(DSN) as c: return len(big_rows(c))
async def wait_notify(conn):
    async for n in conn.notifies(timeout=5, stop_after=1): return n.payload
@app.get("/pg/notify/{word}")
async def pg_notify(word: str):
    async with await psycopg.AsyncConnection.connect(DSN, autocommit=True) as c:
        await c.execute("LISTEN news"); await app.state.aconn.execute("SELECT pg_notify('news', %s)", (word,)); return await wait_notify(c)
def pop(key): return rsync.blpop([key], timeout=1)
@app.get("/rd/blpop/{key}")
def rd_blpop(key: str): return pop(key)
def broken_author(db): db.add(Author(id=1, name="twice")); db.commit()
@app.post("/sa/duplicate")
def sa_duplicate(db: Session = Depends(get_db)): broken_author(db)
