"""uvicorn --reload: edit the code while the app and the dashboard are open."""
from common import *
S = Suite("reload")
def copy(tag):
    d = S.path(tag + "_src"); shutil.copytree(SHOP, d, ignore=shutil.ignore_patterns("__pycache__")); return d
def edit(d, a, b, f="helpers.py", settle=1.5):
    time.sleep(settle)      # uvicorn misses an edit made before its first look at the files
    p = os.path.join(d, f); s = open(p).read(); assert a in s, a
    open(p, "w").write(s.replace(a, b)); t = time.time() + 2; os.utime(p, (t, t))

def scenario(tag, port, dash, hood):
    """Returns what the clients saw, plus facts about the dashboard"""
    d, b, base, seen = copy(tag), f"http://127.0.0.1:{port}", f"http://127.0.0.1:{dash}", {}
    p = S.start(uvi(port, "--reload"), tag, cwd=d, dash=dash, hood=hood); up(port); time.sleep(2)
    seen["first"] = http(b + "/item/10")
    stop, polls = threading.Event(), Counter()
    def page():      # an open Runs page: it asks every 1.5 s, here faster
        while not stop.is_set():
            polls[http(base + "/api/runs?only=all&route=0&after=0", timeout=3)[0]] += 1; stop.wait(0.1)
    if hood: threading.Thread(target=page, daemon=True).start()
    live, k, waits = [], 3, []
    for i in range(5):
        edit(d, f"return n * {k}", f"return n * {k + 1}"); k += 1; t = time.time()
        ok = until(lambda: http(b + "/item/10", timeout=3) == (200, f'{{"n":10,"price":{10 * k}}}'), 20)
        waits.append(round(time.time() - t, 2)); seen[f"edit {i}"] = http(b + "/item/10")
        if hood: live.append(until(lambda: json.loads(http(base + "/api/live", timeout=3)[1])["live"], 5))
    # a request is being answered when the file changes
    with ThreadPoolExecutor(1) as ex:
        f = ex.submit(http, b + "/slow/1?secs=4")
        edit(d, f"return n * {k}", f"return n * {k + 1}"); k += 1
        seen["request open during a reload"] = f.result()
    up(port); until(lambda: http(b + "/item/10")[1] == f'{{"n":10,"price":{10 * k}}}', 10)
    # a mistake is saved, then corrected
    edit(d, "def price(n: int)", "def price(n: int"); time.sleep(2.5)
    seen["during a syntax error"] = http(b + "/item/10", timeout=2)[0]
    edit(d, "def price(n: int", "def price(n: int)"); up(port); time.sleep(1)
    seen["after the correction"] = http(b + "/item/77")
    if hood:
        live.append(until(lambda: json.loads(http(base + "/api/live", timeout=3)[1])["live"], 5))
    time.sleep(.8); stop.set(); time.sleep(.2)
    starts = len(S.truth(p, "startup")); kids = [x.pid for x in family(p)]
    code, t = S.stop(p); left = [x.pid for x in family(p)]
    return p, seen, dict(live=live, polls=dict(polls), starts=starts, code=code, t=t, left=left, k=k, waits=waits, kids=len(kids))

try:
    with ThreadPoolExecutor(2) as ex:
        x, y = ex.submit(scenario, "plain", 20450, 20459, False), ex.submit(scenario, "hood", 20451, 20452, True)
        (p0, seen0, f0), (p1, seen1, f1) = x.result(), y.result()
    S.check("clients see the same through 5 edits, an open request, a syntax error and its correction", seen0, seen1)
    S.check("the dashboard comes back at the same address after each reload", [True] * 6, f1["live"])
    S.check("openhood causes no extra reload", f0["starts"], f1["starts"])
    S.check("a reload is not much slower", f"{f0['waits']}", f1["waits"], ok=max(f1["waits"]) < max(f0["waits"]) + 2)
    S.check("stop: same exit code, nothing left running", (f0["code"], []), (f1["code"], f1["left"]), ok=f0["code"] == f1["code"] and not f1["left"] and f1["t"] < f0["t"] + 2)
    rs = runs(p1.data); tr = Counter(f"/{k}/{n}" for k, n, _ in S.truth(p1, "item", "slow")); got = Counter(r["path"] for r in rs if r["path"].startswith(("/item", "/slow")))
    S.check("every call of every reload saved once, in one database", (1, dict(tr)), (len(dbs(p1.data)), dict(got)))
    outs = list(dict.fromkeys(json.loads(r["output"])["price"] for r in rs if r["path"] == "/item/10"))
    S.check("runs saved under each version of the code keep their own answer", [30, 40, 50, 60, 70, 80, 90], outs)
    db = dbs(p1.data)[0]
    v = q(db, "select is_current from function_version v join function f on f.id=v.function_id where qualname='price'")
    S.check("price(): one version per edit that ran, the last one current", (7, 1), (len(v), sum(x["is_current"] for x in v)))
    S.check("database healthy", ["ok"], [x["integrity_check"] for x in q(db, "pragma integrity_check")])
finally: S.done()
