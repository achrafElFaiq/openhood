"""Calls made in the first seconds after a start, then a stop or a crash. One small project, one larger (300 more files)."""
from common import *
S = Suite("first seconds")
big = S.path("big"); shutil.copytree(SHOP, big, ignore=shutil.ignore_patterns("__pycache__")); os.makedirs(big + "/lib")
for i in range(300):
    open(f"{big}/lib/m{i}.py", "w").write("import os, json\nimport helpers\n" + "".join(f"def f{i}_{j}(a, b=1):\n    x = json.dumps(a)\n    return helpers.price(b) + len(x) + os.getpid()\n\n" for j in range(12)))
def trial(a):
    k, cwd, after, sig = a
    port = 20470 + (k % 10) * 2
    p = S.start(uvi(port), f"t{k}", cwd=cwd, dash=port + 1); up(port); time.sleep(after)
    ans = many([(f"http://127.0.0.1:{port}/item/{j}",) for j in range(20)]); n = sum(x[0] == 200 for x in ans); code = S.stop(p, sig)[0]
    r = runs(p.data, "/item/%") if dbs(p.data) else []
    return n, len(r), sum(x["traced"] for x in r)
def watch(cwd, tag, port, secs):
    """One call every 0.1 s from the start: when does the first run reach the file, when are functions followed"""
    p = S.start(uvi(port), tag, cwd=cwd, dash=port + 1); up(port); t0 = time.time(); file_at = None; n = 0
    while time.time() - t0 < secs:
        http(f"http://127.0.0.1:{port}/item/{n}"); n += 1
        if file_at is None and dbs(p.data):
            try: file_at = round(time.time() - t0, 1) if runs(p.data) else None
            except sqlite3.Error: pass
        time.sleep(0.1)
    rs = saved(p.data, n, "/item/%"); S.stop(p)
    first = next((i for i, r in enumerate(rs) if r["traced"]), None)
    return dict(calls=n, saved=len(rs), first_saved_after_s=file_at, without_functions=sum(not r["traced"] for r in rs), contiguous=first is not None and all(r["traced"] for r in rs[first:]))
try:
    with ThreadPoolExecutor(3) as ex:
        a, b = ex.submit(watch, SHOP, "wsmall", 20490, 5), ex.submit(watch, big, "wbig", 20492, 20)
        plan = [(cwd, after, sig) for cwd, after, sig in [(SHOP, 0, signal.SIGTERM), (SHOP, 1, signal.SIGTERM), (SHOP, 5, signal.SIGTERM), (SHOP, 1, signal.SIGKILL), (SHOP, 5, signal.SIGKILL), (big, 5, signal.SIGTERM)] for _ in range(3)]
        res = list(ex.map(trial, [(k, *x) for k, x in enumerate(plan)]))
    for i in range(0, len(plan), 3):
        cwd, after, sig = plan[i]; got = res[i:i + 3]; name = "larger project" if cwd == big else "small project"
        S.check(f"{name}: 20 calls {after} s after the app answers, then {sig.name} (3 tries): runs saved", [g[0] for g in got], [g[1] for g in got], unspecified=sig == signal.SIGKILL)
    for name, x in (("small project", a.result()), ("larger project (300 files)", b.result())):
        S.check(f"{name}: every call from the first instant is saved in the end", x["calls"], x["saved"])
        S.check(f"{name}: every call from the first instant is saved with its functions", 0, x["without_functions"], ok=x["without_functions"] == 0)
        S.check(f"{name}: time before the first run is in the file", "not documented", x, unspecified=True)
finally: S.done()
