"""Smallest reproductions, one call at a time, 3 separate processes of the app. The server's log proves that each call sent something."""
from common import *
R = Results("small")
def go(module, base, paths, args=(), label=""):
    got = {p: [] for p in paths}
    for k in range(3):
        with Env(f"small-{base}", base) as e, e.run_app(module, True, args=args) as c:
            for p in paths:
                a = e.last(); l, r = e.pglog.stat().st_size, e.rdlog.stat().st_size; c.get(p); i = e.saved(p.split("?")[0], a, 1)[0]["id"]; time.sleep(.05)
                assert len(e.pglog.read_bytes()) > l or e.redis_cmds(r), p
                got[p].append(sorted({x[0] for x in e.external(i)}))
    for p, (fn, what) in paths.items(): R.check(f"{module}.py {p}{label}: {what}: {fn}() shows the address", [True] * 3, [fn in g for g in got[p]])
U = " (uvloop)"
go("mini2", 20160, {"/q_direct": ("q_direct", "psycopg"), "/q_raw": ("q_raw", "SQLAlchemy raw_connection() cursor"), "/q_engine": ("q_engine", "SQLAlchemy text()"), "/q_driver": ("q_driver", "SQLAlchemy exec_driver_sql()"), "/q_creator": ("q_creator", "SQLAlchemy with creator=")})
P = {"/pg/start": ("sync_q", "psycopg connection opened at startup"), "/pg/astart": ("async_q", "psycopg async connection opened at startup"), "/rd/start": ("rget", "redis connection opened at startup"), "/rd/astart": ("arget", "redis.asyncio connection opened at startup"),
     "/rd/arun": ("arget", "redis.asyncio, first call"), "/rd/arun?again=1": ("arget", "redis.asyncio, connection reused from the call before")}
PO = {"/pg/open": ("open_sync", "psycopg.connect() alone"), "/pg/aopen": ("open_async", "AsyncConnection.connect() alone")}
go("mini", 20170, {**P, **PO}, ["--loop", "uvloop"], U)
go("mini", 20170, P, ["--loop", "asyncio"], " (asyncio loop)")
R.save()
