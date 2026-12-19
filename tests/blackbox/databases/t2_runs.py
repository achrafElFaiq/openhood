"""One call at a time: what is saved of each run, against what the two servers received."""
from common import *
R = Results("runs")
# path -> functions that send, by port. Written from the source of apps/shop.py and confirmed below by the servers' logs.
EXP = {
 "/pg/sync/1": {("fetch_item", "PG")}, "/pg/async/2": {("afetch_item", "PG")}, "/pg/shared/3": {("shared_fetch", "PG")},
 "/pg/gather": {("afetch_item", "PG")}, "/pg/cursor": {("pg_cursor", "PG"), ("open_cursor", "PG")},
 "/pg/server-cursor": {("pg_server_cursor", "PG"), ("aserver_rows", "PG")}, "/pg/copy": {("pg_copy.<locals>.gen", "PG"), ("rows_csv", "PG")},
 "/pg/pipeline": {("pg_pipeline", "PG")}, "/pg/vals": {("pg_vals", "PG"), ("read_vals", "PG")},
 "/pg/big": {("pg_big", "PG"), ("big_rows", "PG")}, "/pg/timeout": {("slow_query", "PG")}, "/pg/killed": {("killed", "PG")},
 "POST /pg/rollback/900": {("pg_rollback", "PG"), ("half_write", "PG")}, "POST /pg/background/3": {("audit", "PG")},
 "/sa/author/1": {("load_author", "PG")}, "/sa/n1": {("list_authors", "PG"), ("titles", "PG")}, "/sa/result": {("lazy_result", "PG")},
 "/sa/expired": {("expire_then_return", "PG")}, "/sa/lazy-query": set(),
 "/rd/aside/4": {("cache_get", "RD"), ("fetch_item", "PG"), ("cache_set", "RD")}, "/rd/aside/4 ": {("cache_get", "RD")},
 "/rd/async/k": {("acache", "RD")}, "/rd/fresh/k": {("rd_fresh", "RD")}, "/rd/wrongtype/w": {("wrong_type", "RD")},
 "POST /rd/pipe/pp": {("rd_pipe", "RD")}, "POST /rd/pipe-unsent/u": {("cache_get", "RD")}, "/rd/pubsub/c": {("rd_pubsub", "RD")}, "/rd/blpop/q": {("pop", "RD")},
 "/many/none/5": set(),
}
OPTIONAL = {("get_db", "PG")}  # the ROLLBACK at the end of the dependency: not counted either way
def one(e, c, key, **k):
    m, p = key.strip().split(" ") if " " in key.strip() else ("GET", key.strip())
    a = e.last(); r = c.request(m, p, **k); rows = e.saved(p.split("?")[0], a, 1); time.sleep(.05); return r, rows
with Env("runs", 20130) as e, e.run_app("shop", True) as c:
    name = {e.pg: "PG", e.rd: "RD"}
    for key, want in EXP.items():
        l, rl = e.pglog.stat().st_size, e.rdlog.stat().st_size
        r, rows = one(e, c, key); got = {(f, name.get(p, p)) for f, h, p, *_ in e.external(rows[0]["id"])} - OPTIONAL
        seen = ({"PG"} if e.statements(l) else set()) | ({"RD"} if e.redis_cmds(rl) else set())
        assert {p for _, p in want} == seen, (key, want, seen)      # the test's own expectation agrees with the servers
        R.check(f"{key}: functions that reached the network", sorted(want), sorted(got))
        R.check(f"{key}: one run, status and answer", (1, r.status_code), (len(rows), rows[0]["status"]))
    # calls, arguments, results
    def tree(p):
        i = e.saved(p)[-1]["id"]; return [(k["qualname"], k["parent_step"], [(a["name"], a["value"]) for a in json.loads(k["inp"])], k["out"]) for k in e.calls(i)]
    R.check("/pg/sync/1 calls", [("pg_sync", None, [("id", "1")], "{'id': 1, 'name': 'item-1', 'price': 1.25}"), ("fetch_item", 0, [("id", "1")], "{'id': 1, 'name': 'item-1', 'price': 1.25}")], tree("/pg/sync/1"))
    R.check("/sa/n1 lazy loads: titles() called once per author", 4, sum(t[0] == "titles" for t in tree("/sa/n1")))
    R.check("/pg/gather: 3 overlapping calls with their own argument", ["1", "2", "3"], sorted(t[2][0][1] for t in tree("/pg/gather") if t[0] == "afetch_item"))
    i = e.saved("/pg/gather")[-1]["id"]; R.check("/pg/gather: overlapping calls share their order number", 1, len({k["order_no"] for k in e.calls(i) if k["qualname"] == "afetch_item"}))
    big = [k for k in e.calls(e.saved("/pg/big")[-1]["id"]) if k["qualname"] == "big_rows"][0]; R.check("/pg/big: 50000 rows returned, the saved value is cut", "< 100 kB", f"{len(big['out'])} B", len(big["out"]) < 100_000)
    # errors: class, handled by a function of the project, left the app
    def errs(p): i = e.saved(p)[-1]["id"]; n = {k["step"]: k["qualname"] for k in e.calls(i)}; return [(x["exception"].split(".")[-1], x["code"], n.get(x["raised_step"]), n.get(x["caught_step"]), x["escaped"]) for x in e.errors(i)]
    R.check("rollback: DivisionByZero raised in half_write, handled in pg_rollback", [("DivisionByZero", None, "half_write", "pg_rollback", 0)], errs("/pg/rollback/900"))
    R.check("wrong type: ResponseError handled", [("ResponseError", None, "wrong_type", "rd_wrongtype", 0)], errs("/rd/wrongtype/w"))
    R.check("timeout: QueryCanceled handled, then HTTPException 504", {("QueryCanceled", "slow_query", "pg_timeout"), ("HTTPException", "pg_timeout", None)}, {(a, r, g) for a, _, r, g, _ in errs("/pg/timeout")})
    R.check("killed connection: AdminShutdown not handled, status 500", (500, [("AdminShutdown", None, "killed", None, 1)]), (e.saved("/pg/killed")[-1]["status"], errs("/pg/killed")))
    it = {"id": 2000, "name": "n", "price": "1.00"}
    one(e, c, "POST /pg/items", json=it); r, rows = one(e, c, "POST /pg/items", json=it)
    R.check("duplicate: UniqueViolation handled in pg_create, HTTPException 409 sent", (409, {("UniqueViolation", "insert_item", "pg_create"), ("HTTPException", "pg_create", None)}), (rows[0]["status"], {(a, r, g) for a, _, r, g, _ in errs("/pg/items")}))
    r, rows = one(e, c, "POST /pg/raw-items", json=it); R.check("duplicate not handled: 500, UniqueViolation left the app", (500, [("UniqueViolation", None, "insert_item", None, 1)]), (rows[0]["status"], errs("/pg/raw-items")))
    r, rows = one(e, c, "POST /sa/duplicate"); R.check("SQLAlchemy IntegrityError left the app", (500, ("IntegrityError", "broken_author", None, 1)), (rows[0]["status"], next(((a, r, g, x) for a, _, r, g, x in errs("/sa/duplicate") if a == "IntegrityError"), None)))
    for p, port in (("/pg/down", "Postgres"), ("/rd/down", "Redis")):
        r, rows = one(e, c, p); R.check(f"{port} refused the connection: error recorded as handled", 1, sum(x["caught_step"] is not None for x in e.errors(rows[0]["id"])))
        R.check(f"{port} refused the connection: address shown", "not documented", str(e.external(rows[0]["id"])), "unspecified")
    # content of the exchange
    def wire(p): return [w for k in e.calls(e.saved(p)[-1]["id"]) for w in json.loads(k["detail"] or "{}").get("wire", [])]
    one(e, c, "/rd/aside/5"); one(e, c, "/rd/aside/5"); w = wire("/rd/aside/5")
    R.check("redis content: sent and received exactly", [("*2\r\n$3\r\nGET\r\n$6\r\nitem:5\r\n", "$6\r\nitem-5\r\n")], [(x["out"], x["back"]) for x in w])
    api = httpx.get(f"http://127.0.0.1:{e.oh}/api/saved?id={e.saved('/pg/sync/1')[-1]['id']}").json()
    R.check("Postgres from C: address and line shown, no content", (["localhost"], []), (sorted({x["host"] for x in api["external"]}), [k for k in api["calls"] if "wire" in k["detail"]]))
    # dashboard run of the same routes
    def dash(p):
        a = e.last(); j = httpx.post(f"http://127.0.0.1:{e.oh}/api/run", json={"method": "GET", "path": p, "headers": [], "body": None}); rows = e.saved(p, a, 1); return (rows[0]["source"], {(f, name.get(q, q)) for f, h, q, *_ in e.external(rows[0]["id"])} - OPTIONAL) if rows else (j.status_code, j.text[:200])
    dash("/rd/async/k")      # the pub/sub test closed the connection: this call opens it again, the next one reuses it
    for p in ("/pg/sync/1", "/sa/author/1", "/rd/async/k"): R.check(f"{p} run from the dashboard", ("dashboard", EXP[p]), dash(p))
    # secrets
    for p in ("/sec/kwarg", "/sec/url"): one(e, c, p)
    time.sleep(.5); d = e.db(); bodies = "\n".join(x[0] for x in d.execute("select body from payload")) + "\n".join(x[0] for x in d.execute("select message from error"))
    R.check("argument named password (Postgres) hidden", False, "pg-KWARG-secret" in bodies)
    R.check("password inside a connection URL passed as an argument", "docs: hidden when recognisable", "in clear" if "pg-URL-secret" in bodies else "hidden", "pass" if "pg-URL-secret" not in bodies else "unspecified")
    R.check("Redis AUTH password in the saved content sent", "docs disagree: 'Secrets are hidden' / 'a secret written as plain text cannot be recognised'", "in clear" if "r3dis-pass-word" in "".join(x["out"] for x in wire("/rd/fresh/k")) else "hidden", "pass" if "r3dis-pass-word" not in bodies else "unspecified")
R.save()
