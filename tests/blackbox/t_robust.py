from harness import *
import json, shutil, socket, concurrent.futures as cf, random
fk = start_fakes()
def safe(name, fn):
    import traceback
    try: fn()
    except Exception as e: check(name, "no exception", "EXC " + repr(e) + traceback.format_exc()[-300:], False)
REQS = [("GET", "/items/5?q=xx", None), ("POST", "/items", {"name": "pen", "price": 2.5}), ("POST", "/items", {"name": "pen"}),
        ("GET", "/nested", None), ("GET", "/async", None), ("GET", "/stream", None), ("GET", "/vars", None), ("GET", "/boom", None),
        ("GET", "/handled", None), ("GET", "/http409", None), ("GET", "/secret", None), ("GET", "/ext/httpx_sync?rid=Z", None),
        ("GET", "/ext/c?rid=Z", None), ("GET", "/ext/auth?rid=Z", None), ("GET", "/nope", None), ("GET", "/openapi.json", None)]
def snapshot(port):
    out = []
    for m, p, b in REQS:
        r = httpx.request(m, f"http://127.0.0.1:{port}{p}", json=b, timeout=30)
        h = {k: v for k, v in r.headers.items() if k.lower() not in ("date",)}
        out.append((m, p, r.status_code, h, r.content))
    return out
# ---------- 10 switches & response equality ----------
def t_equal():
    base = App(BB+"/apps/core", "core", 9108, None, env={"NO_OPENHOOD_CALL": "1"}).start(wait_dash=False)
    try: s0 = snapshot(9108)
    finally: base.stop()
    a = App(BB+"/apps/core", "core", 9109, 9110, data=BB+"/data/eq").start().ready()
    try: s1 = snapshot(9109)
    finally: a.stop()
    diffs = [(x[0], x[1], x[2], y[2], x[3] if x[3] != y[3] else "", (x[4][:80], y[4][:80]) if x[4] != y[4] else "") for x, y in zip(s0, s1) if x[2:] != y[2:]]
    check("responses identical with and without openhood (status, headers, body) over 16 requests", "no diffs", diffs, not diffs)
    off = App(BB+"/apps/core", "core", 9111, 9112, data=BB+"/data/off", env={"OPENHOOD": "0"}).start(wait_dash=False)
    try:
        time.sleep(2); s2 = snapshot(9111); time.sleep(0.5)
        check("OPENHOOD=0: no dashboard port opened", "9112 closed", port_open(9112), not port_open(9112))
        d2 = [(x[1], x[2], y[2]) for x, y in zip(s0, s2) if x[2:] != y[2:]]
        check("OPENHOOD=0: app responses unchanged", "no diffs", d2, not d2)
        files = [os.path.join(dp, f) for dp, dn, fn in os.walk(BB+"/data/off") for f in fn]
        check("OPENHOOD=0: nothing saved", [], files, not files)
    finally: off.stop()
#safe("equal", t_equal)
def t_pytest():
    for label, env, mod in [("PYTEST_CURRENT_TEST env set", {"PYTEST_CURRENT_TEST": "test_x.py::test_a (call)"}, "core"),
                            ("module named pytest imported", {"PYTHONPATH": BB+"/apps:"+BB+"/apps/fakepytest"}, "core_pt")]:
        a = App(BB+"/apps/core", mod, 9113, 9114, data=BB+"/data/pt", env=env).start(wait_dash=False)
        try:
            time.sleep(3); ok = httpx.get(a.url("/nested")).status_code == 200
            check(f"pytest switch ({label}): dashboard off, app works", "9114 closed, 200", (port_open(9114), ok), not port_open(9114) and ok)
        finally: a.stop()
#safe("pytest", t_pytest)
def t_nosave():
    shutil.rmtree(BB+"/data/nosave", ignore_errors=True)
    a = App(BB+"/apps/core", "core", 9115, 9116, data=BB+"/data/nosave", env={"SAVE": "0"}).start().ready(path="/api/live")
    try:
        time.sleep(20)
        for _ in range(3): httpx.get(a.url("/nested"))
        time.sleep(1); r = a.dash("/api/runs"); print("nosave /api/runs:", str(r)[:200])
        dbs = [f for dp, dn, fn in os.walk(BB+"/data/nosave") for f in fn if f.endswith(".db")]
        check("save=False: no runs saved", "0 runs / no db file", (r.get("total"), dbs), not r.get("runs") and not dbs)
    finally: a.stop()
safe("nosave", t_nosave)
# ---------- port taken ----------
def t_port_taken():
    # case A: dashboard port taken, app port NOT adjacent
    blocker = socket.socket(); blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); blocker.bind(("127.0.0.1", 9117)); blocker.listen()
    try:
        a = App(BB+"/apps/core", "core", 9195, 9117, data=BB+"/data/pt3").start(wait_dash=False)
        try:
            time.sleep(3)
            ok = httpx.get(a.url("/nested")).status_code
            check("dashboard port taken (app port elsewhere): app serves", 200, ok, ok == 200)
            live = None
            try: live = httpx.get("http://127.0.0.1:9118/api/live", timeout=5).status_code
            except Exception as e: live = repr(e)
            check("dashboard port taken: dashboard on next free port 9118", 200, live, live == 200)
        finally: a.stop()
    finally: blocker.close()
    # case B: dashboard port taken, next port is the app's own port
    blocker = socket.socket(); blocker.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); blocker.bind(("127.0.0.1", 9117)); blocker.listen()
    try:
        try:
            a = App(BB+"/apps/core", "core", 9118, 9117, data=BB+"/data/pt2").start(wait_dash=False)
        except RuntimeError as e:
            check("dashboard port taken + next port = app port: app still starts", "app serves on 9118", str(e)[-160:], False); return
        try:
            time.sleep(3)
            ok = httpx.get(a.url("/nested")).status_code
            check("dashboard port taken: app still serves", 200, ok, ok == 200)
            nxt = None
            for p in range(9119, 9125):
                if port_open(p):
                    try:
                        if httpx.get(f"http://127.0.0.1:{p}/api/live", timeout=3).status_code in (200, 503): nxt = p; break
                    except Exception: pass
            check("dashboard port taken + next port = app port: dashboard on another free port", "9119", nxt, nxt == 9119)
            print(open(BB+"/logs/core_9118.log").read()[-300:])
        finally: a.stop()
    finally: blocker.close()
safe("port", t_port_taken)
# ---------- warm-up loss + persistence + robustness ----------
def t_main():
    shutil.rmtree(BB+"/data/rob", ignore_errors=True)
    a = App(BB+"/apps/core", "core", 9191, 9192, data=BB+"/data/rob").start()
    early = [httpx.get(a.url(f"/items/{k}?q=early")).status_code for k in range(3)]
    wt = a.ready() and None
    time.sleep(1)
    runs = a.dash("/api/runs")["runs"]
    n_early = sum(1 for r in runs if "early" in (r["input"] or ""))
    check("requests sent right after start (dashboard still 'Reading the code') are saved", 3, n_early, n_early == 3)
    try:
        before_total = a.dash("/api/runs")["total"]
        # large json body
        big = "x" * 5_000_000
        r = httpx.post(a.url("/big"), json={"data": big}, timeout=60)
        check("large 5 MB JSON body: response correct", {"n": 5000000, "head": "xxxxxxxxxx"}, r.json(), r.status_code == 200 and r.json() == {"n": 5000000, "head": "xxxxxxxxxx"})
        # binary non-utf8
        blob = bytes(random.Random(1).randrange(256) for _ in range(300_000)) + b"\xff\xfe\x00\x80"
        r = httpx.post(a.url("/bin"), content=blob, headers={"content-type": "application/octet-stream"}, timeout=60)
        check("binary non-UTF-8 body: response byte-exact", "reversed bytes", len(r.content), r.content == blob[::-1])
        r2 = httpx.post(a.url("/echo_raw"), content=b"\x80\x81\xfe", timeout=30)
        check("binary query to bytes param: status same as plain FastAPI", "200 or 422 (same as no-openhood)", r2.status_code, r2.status_code in (200, 422))
        time.sleep(1.5)
        rr = a.dash("/api/runs")["runs"]
        bigr = [x for x in rr if x["path"] == "/big"]; binr = [x for x in rr if x["path"] == "/bin"]
        check("large body run saved", "1 run status 200", [(x["status"], x["output_size"]) for x in bigr], len(bigr) == 1 and bigr[0]["status"] == 200)
        check("binary body run saved", "1 run status 200", [(x["status"], x["output_size"], x["input_label"], x["output_label"]) for x in binr], len(binr) == 1 and binr[0]["status"] == 200)
        if bigr:
            sv = a.dash("/api/saved", id=bigr[0]["id"]); L = len(json.dumps(sv))
            check("large body: saved run size capped (long values cut)", "< 1 MB", L, L < 1_000_000)
        # 300 requests, 30 concurrent
        paths = ["/nested", "/multi", "/vars", "/boom", "/handled", "/ext/httpx_sync?rid=M", "/items/1?q=m"]
        def one(k):
            return httpx.get(a.url(paths[k % len(paths)]), timeout=60).status_code
        with cf.ThreadPoolExecutor(30) as ex: sts = list(ex.map(one, range(300)))
        exp_st = [500 if paths[k % len(paths)] == "/boom" else 200 for k in range(300)]
        check("300 requests (30 concurrent): all statuses as expected", "no mismatch", sum(x != y for x, y in zip(sts, exp_st)), sts == exp_st)
        time.sleep(3)
        tot = a.dash("/api/runs")["total"]
        check("300 requests: 300 new runs saved", before_total + 3 + 300, tot, tot == before_total + 3 + 300)
        ov = a.dash("/api/overview")
        check("overview total consistent after 300", tot, ov["total"], ov["total"] == tot)
        nb = [x for x in ov["routes"] if x["path"] == "/boom"]
        check("overview /boom failed count after 300 (43 expected)", 43, nb and (nb[0]["runs"], nb[0]["failed"]), nb and nb[0]["runs"] == 43 and nb[0]["failed"] == 43)
        print("overview warnings:", json.dumps(ov["warnings"])[:300], "lost", ov.get("lost"))
        check("overview: lost = 0", 0, ov.get("lost"), ov.get("lost") == 0)
        # after / before params
        ids = sorted(x["id"] for x in a.dash("/api/runs")["runs"])
        mid = ids[len(ids)//2]
        af = a.dash("/api/runs", after=mid)["runs"]
        check("/api/runs after=<id> returns only newer runs", f"all id > {mid}", (min([x["id"] for x in af], default=None), len(af)), af and all(x["id"] > mid for x in af))
        bf = a.dash("/api/runs", before=mid)["runs"]
        check("/api/runs before=<id> returns only older runs (<=100)", f"all id < {mid}", (max([x["id"] for x in bf], default=None), len(bf)), bf and all(x["id"] < mid for x in bf) and len(bf) <= 100)
        allp = a.dash("/api/runs")["runs"]
        check("/api/runs page size 100", 100, len(allp), len(allp) == 100)
        # new facts: second identical run teaches nothing
        nn = [x for x in a.dash("/api/runs")["runs"] if x["path"] == "/nested"]
        check("New: repeated identical runs teach nothing new", "{} for latest /nested", nn[0]["new"], nn[0]["new"] == {})
        # map edges
        rid = [x["id"] for x in a.dash("/api/runs")["routes"] if x["path"] == "/nested"][0]
        kn = a.dash("/api/known", route=rid)
        fid = {f["id"]: f["qualname"] for f in kn["functions"]}
        edges = {(("ROUTE" if e["a"] is None else fid.get(e["a"])), fid.get(e["b"])) for e in kn["calls"] if e["route"] in (rid, None)}
        exp = {("ROUTE", "nested"), ("nested", "a_level"), ("a_level", "b_level"), ("b_level", "c_level")}
        check("map (/api/known): edges route>nested>a>b>c", exp, edges, exp <= edges)
        ex_rid = [x["id"] for x in a.dash("/api/runs")["routes"] if x["path"] == "/ext/httpx_sync"][0]
        kf = [f for f in a.dash("/api/known", route=ex_rid)["functions"] if f["qualname"] == "call_httpx_sync"]
        check("map: function external address listed", "localhost:9150", kf and kf[0]["external"], kf and "9150" in json.dumps(kf[0]["external"]))
        sample_ids = [x["id"] for x in a.dash("/api/runs")["runs"][:5]]
        saved_before = {i: a.dash("/api/saved", id=i) for i in sample_ids}
    finally:
        a.stop()
    b = App(BB+"/apps/core", "core", 9191, 9192, data=BB+"/data/rob").start().ready()
    try:
        tot2 = b.dash("/api/runs")["total"]
        check("persistence: run count same after restart", tot, tot2, tot == tot2)
        same = all(b.dash("/api/saved", id=i) == saved_before[i] for i in sample_ids)
        check("persistence: /api/saved identical after restart (5 runs)", "identical", same, same)
        httpx.get(b.url("/nested")); time.sleep(1)
        check("persistence: new runs continue numbering", tot + 1, b.dash("/api/runs")["total"], b.dash("/api/runs")["total"] == tot + 1)
    finally: b.stop()
safe("main", t_main)
if fk: fk.terminate()
save("robust")
print("passed", sum(r["ok"] for r in RESULTS), "failed", sum(not r["ok"] for r in RESULTS))
