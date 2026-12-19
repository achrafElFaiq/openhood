"""Many requests at once: 600 calls, 40 at a time. Ground truth: the number in each path, in each SQL text and in each Redis key."""
import collections, random
from concurrent.futures import ThreadPoolExecutor
from common import *
LOOP = sys.argv[1] if len(sys.argv) > 1 else "uvloop"
R = Results("many-" + LOOP); N = 600; B = 0 if LOOP == "uvloop" else 40
KIND = ["sync", "async", "sa", "none", "rd", "shared"]
PATH = {"sync": "/many/sync/{}", "async": "/many/async/{}", "sa": "/many/sa/{}", "none": "/many/none/{}", "rd": "/rd/async/k{}", "shared": "/pg/shared/{}"}
jobs = [(KIND[i % 6], 10_000 + i if KIND[i % 6] != "shared" else 1 + i % 200) for i in range(N)]; random.Random(7).shuffle(jobs)
def want(k, n): return {"sync": 2 * n, "async": 2 * n, "sa": n, "none": n, "rd": f"v-k{n}", "shared": {"id": n, "name": f"item-{n}", "price": f"{n * 1.25:.2f}"}}[k]
def fire(e, c):
    def one(j):
        r = c.get(PATH[j[0]].format(j[1])); return j, r.status_code, r.json()
    t = time.time()
    with ThreadPoolExecutor(40) as ex: out = list(ex.map(one, jobs))
    return out, time.time() - t
res = {}
for on in (False, True):
    with Env(f"many-{LOOP}-" + ("on" if on else "off"), B + (20140 if on else 20150)) as e, e.run_app("shop", on, args=["--loop", LOOP]) as c:
        a = e.last() if on else 0; l, rl = e.pglog.stat().st_size, e.rdlog.stat().st_size
        out, sec = fire(e, c); bad = [(j, s, b) for j, s, b in out if s != 200 or b != want(*j)]
        R.check(f"openhood {'on' if on else 'off'}: wrong answers in {N} calls", [], bad[:5]); res[on] = sec
        time.sleep(.5); res[f"sel{on}"] = collections.Counter(re.sub(r"\$\d|\d+", "N", s) for _, s in e.statements(l) if s.startswith("SELECT")); res[f"rd{on}"] = sorted(x["cmd"] for x in e.redis_cmds(rl) if x["cmd"][0] in ("GET", "SET"))
        if not on: continue
        rows = e.saved(None, a, N, 20); R.check("one run saved per call", N, len(rows))
        R.check("paths saved are the paths called", collections.Counter(PATH[k].format(n) for k, n in jobs) == collections.Counter(r["path"] for r in rows), True)
        by, wrong = collections.defaultdict(lambda: [0, 0, 0]), collections.defaultdict(list)
        FN = {"sync": {"many_sync", "work_sync"}, "async": {"many_async", "work_async"}, "sa": {"get_db", "many_sa", "work_sa"}, "none": {"many_none"}, "rd": {"rd_async", "acache"}, "shared": {"pg_shared", "shared_fetch"}}
        PORT = {"sync": {e.pg, e.rd}, "async": {e.pg, e.rd}, "sa": {e.pg}, "none": set(), "rd": {e.rd}, "shared": {e.pg}}
        for r in rows:
            k = next(k for k in KIND if r["path"].startswith(PATH[k].split("{")[0])); n = re.search(r"(\d+)$", r["path"])[1]
            cs, ext = e.calls(r["id"]), e.external(r["id"])
            if not r["traced"]: wrong["not traced"].append(r["path"])
            if {x["qualname"] for x in cs} != FN[k] or len(cs) != len(FN[k]): wrong["functions"].append((r["path"], [x["qualname"] for x in cs]))
            args = {a["value"].strip("'") for x in cs for a in json.loads(x["inp"]) if a["name"] in ("n", "id", "key")}
            if args != {("k" if k == "rd" else "") + n}: wrong["arguments"].append((r["path"], args))
            ports = {x[2] for x in ext}
            if ports - PORT[k]: wrong["address of another request"].append((r["path"], ext))
            for x in cs:
                for w in json.loads(x["detail"] or "{}").get("wire", []):
                    keys = set(re.findall(r"(?:many:|\bk)(\d{5})\b", w["out"]))
                    if keys - {n}: wrong["content of another request"].append((r["path"], keys))
            for j, p in enumerate((e.pg, e.rd)):
                if p in PORT[k]: by[k, "PG" if j == 0 else "RD"][0] += 1; by[k, "PG" if j == 0 else "RD"][1] += p in ports
        for w in ("not traced", "functions", "arguments", "address of another request", "content of another request"): R.check(f"runs with a mistake: {w}", [], wrong[w][:4] + ([f"... {len(wrong[w])} in all"] if len(wrong[w]) > 4 else []))
        for (k, p), (tot, ok, _) in sorted(by.items()): R.check(f"{PATH[k]}: runs that show the {p} address ", tot, ok, "pass" if tot == ok else "fail" if k == "sa" or (k, p, LOOP) in (("rd", "RD", "uvloop"), ("async", "RD", "uvloop")) else "unspecified")  # fail: also missing when called alone (t4_small.py); otherwise the documented known issue
        d = e.db(); o = {x["path"]: x["body"] for x in d.execute("select r.path, p.body from run r join payload p on p.id = r.output_id where r.id > ?", (a,))}
        R.check("saved output is the answer of that call", [], [(p, b) for j in jobs if j[0] in ("sync", "async", "sa", "none") for p in [PATH[j[0]].format(j[1])] for b in [o.get(p)] if b != str(want(*j))][:4])
R.check("same SELECT statements with and without openhood", dict(res["selFalse"]), dict(res["selTrue"]))
R.check("same Redis GET and SET with and without openhood", True, res["rdFalse"] == res["rdTrue"])
R.check(f"time for {N} calls", f"not documented (without: {res[False]:.2f} s)", f"{res[True]:.2f} s", "unspecified")
R.save()
