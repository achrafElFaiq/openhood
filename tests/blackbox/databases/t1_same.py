"""Same app with and without openhood: same answers, same statements at Postgres, same commands at Redis."""
from common import *
R = Results("same")
item = {"id": 1000, "name": "new", "price": "9.99"}
CALLS = [("GET", p) for p in """/pg/sync/1 /pg/async/2 /pg/shared/3 /pg/sync/9999 /pg/vals /pg/cursor /pg/server-cursor /pg/copy /pg/pipeline /pg/down /pg/gather /pg/timeout /pg/killed /pg/big /pg/notify/hello
 /sa/author/1 /sa/author/99 /sa/n1 /sa/result /sa/expired /sa/detached /sa/lazy-query /rd/aside/4 /rd/aside/4 /rd/async/k /rd/fresh/k /rd/wrongtype/w /rd/down /rd/pubsub/c /rd/blpop/none /sec/kwarg /sec/url""".split()]
CALLS += [("POST", "/pg/items"), ("POST", "/pg/items"), ("POST", "/pg/raw-items"), ("POST", "/pg/rollback/900"), ("POST", "/pg/background/3"), ("PUT", "/sa/author/2?name=Zo%C3%AB"), ("GET", "/sa/author/2"),
          ("POST", "/sa/duplicate"), ("POST", "/rd/pipe/pp"), ("POST", "/rd/pipe-unsent/u")] + [("GET", "/sa/author/1")] * 8 + [("GET", "/pg/shared/3")] * 8
def go(on):
    with Env("same-" + ("on" if on else "off"), 20110 if on else 20120) as e, e.run_app("shop", on) as c:
        if not on: c.get("/many/none/0")
        out = []
        for m, p in CALLS:
            l, r = e.pglog.stat().st_size, e.rdlog.stat().st_size
            a = c.request(m, p, json=item if "items" in p else None); time.sleep(.06)
            txt = a.text.replace(str(e.pg), "PG").replace(str(e.rd), "RD")
            out.append((f"{m} {p}", (a.status_code, a.headers.get("content-type"), txt), sorted(re.sub(r"pg_terminate_backend\(\d+\)", "pg_terminate_backend(N)", s) for _, s in e.statements(l)), [x["cmd"] for x in e.redis_cmds(r)]))
        return out
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(2) as ex: off, on = ex.map(go, (False, True))
for i, (x, y) in enumerate(zip(off, on)):
    R.check(f"#{i} {x[0]} answer", x[1], y[1]); R.check(f"#{i} {x[0]} statements sent to Postgres", x[2], y[2]); R.check(f"#{i} {x[0]} commands sent to Redis", x[3], y[3])
R.save()
