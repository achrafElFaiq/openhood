from harness import *
import json, threading, sys, collections
ML = marker_lines(BB + "/apps/conc/conc.py")
MODE = sys.argv[1] if len(sys.argv) > 1 else "main"   # main | bg
REPEAT = int(sys.argv[2]) if len(sys.argv) > 2 else 1

def all_runs(a):
    out, before = [], None
    while True:
        r = a.dash("/api/runs", **({"before": before} if before else {}))["runs"]
        r = [x for x in r if x["id"] not in {y["id"] for y in out}]
        if not r: break
        out += r; before = min(x["id"] for x in r)
    return out

def fire(a, reqs):
    """reqs: list of (route, i, s). Fires all at the same time (or one by one in seq mode)."""
    if MODE == "seq":
        res = {}
        with httpx.Client(timeout=60) as c:
            for (route, i, s) in reqs:
                r = c.get(a.url(route), params={"i": i, "s": s}); res[(route, i, s)] = (r.status_code, r.json())
        return res
    bar = threading.Barrier(len(reqs)); res = {}
    def one(route, i, s):
        with httpx.Client(timeout=60) as c:
            bar.wait()
            r = c.get(a.url(route), params={"i": i, "s": s})
            res[(route, i, s)] = (r.status_code, r.json())
    ts = [threading.Thread(target=one, args=q) for q in reqs]
    [t.start() for t in ts]; [t.join() for t in ts]
    return res

def expected(route, i, s, body):
    L = ML
    if route == "/a/py": return [("py_httpx", L["py_httpx"], 9150, 1)], f'"{s}-{i}"'
    if route == "/a/sock": return [("py_sock", L["py_sock_conn"], 9160+i, 1), ("py_sock", L["py_sock_send"], 9160+i, 1)], f"PS-{s}-{i}"
    if route == "/a/async": return [("py_async", L["py_async"], 9150, 1)], f'"{s}-{i}"'
    if route == "/b/c": return [("c_own", L["c_conn"], 9160+i, 1), ("c_own", L["c_query"], 9160+i, 1)], None
    if route == "/c/pool": return [("c_pool", L["c_pool"], body["port"], 1)], None
    if route == "/e/fast": return [("c_fast", L["fast_conn"], 9160+i, 1), ("c_fast", L["fast_q"], 9160+i, 10)], None
    if route == "/f/par": return [("par_one", L["par1_conn"], 9160+i, 1), ("par_one", L["par1_q"], 9160+i, 1), ("par_two", L["par2_conn"], 9120+i, 1), ("par_two", L["par2_q"], 9120+i, 1)], None

def score(a, reqs, res, batch_rids):
    runs = all_runs(a)
    by = {}
    for r in runs:
        try: q = json.loads(r["input"] or "{}").get("query", {})
        except Exception: continue
        by[(r["path"], int(q.get("i", -1)), q.get("s"))] = r
    exp_total = found = wrong = missing_runs = content_ok = content_exp = foreign_content = 0
    details = []
    for (route, i, s) in reqs:
        st, body = res[(route, i, s)]
        exp, needle = expected(route, i, s, body)
        exp_total += sum(e[3] for e in exp)
        r = by.get((route, i, s))
        if r is None:
            missing_runs += 1; details.append(("NO RUN", route, i)); continue
        sv = a.dash("/api/saved", id=r["id"])
        steps = {c["step"]: c for c in sv["calls"]}
        act = collections.Counter()
        for e in sv["external"]:
            c = steps.get(e["step"])
            act[(c["qualname"] if c else "?", (c["detail"]["head"] if c else 0) + e["line_offset"], e["port"])] += e["times"]
        expc = collections.Counter({(q, l, p): n for q, l, p, n in exp})
        for k, n in expc.items(): found += min(n, act.get(k, 0))
        for k, n in act.items():
            extra = n - expc.get(k, 0)
            if extra > 0:
                wrong += extra; details.append(("WRONG", route, i, s, k, extra))
        for k, n in expc.items():
            if act.get(k, 0) < n: details.append(("MISS", route, i, s, k, n - act.get(k, 0)))
        wires = [w for c in sv["calls"] for w in ((c.get("detail") or {}).get("wire") or [])]
        blob = json.dumps(wires)
        if needle:
            content_exp += 1; content_ok += (needle in blob) or (needle.strip('"') in blob)
        for other in batch_rids:
            if other != (i, s) and (f"{other[1]}-{other[0]}\\\"" in blob or f"-{other[1]}-{other[0]}\"" in blob):
                foreign_content += 1; details.append(("FOREIGN CONTENT", route, i, other))
    details.sort(key=lambda d: d[0] != "WRONG")
    return dict(found=found, exp=exp_total, wrong=wrong, missing_runs=missing_runs, content=f"{content_ok}/{content_exp}", foreign_content=foreign_content, details=details[:40], wrong_details=[d for d in details if d[0] != "MISS"])

SCEN = {
 "a_py_httpx": ["/a/py"], "a_py_socket": ["/a/sock"], "a_async_shared_client": ["/a/async"],
 "b_c_own_conn": ["/b/c"], "c_pool_shared": ["/c/pool"], "e_c_fast_x10": ["/e/fast"], "f_two_threads": ["/f/par"],
 "g_mixed": ["/a/py", "/a/sock", "/b/c", "/c/pool", "/e/fast", "/f/par", "/a/async"],
}
if MODE == "bg":
    SCEN = {"d_bg_mixed": ["/a/py", "/a/sock", "/b/c", "/c/pool", "/e/fast"]}
fk = start_fakes()
import shutil; shutil.rmtree(BB + f"/data/conc_{MODE}", ignore_errors=True)
a = App(BB+"/apps/conc", "conc", 9106, 9107, data=BB + f"/data/conc_{MODE}", env={"BG": "1" if MODE == "bg" else "0"}).start().ready()
OUT = []
try:
    httpx.get(a.url("/a/py"), params={"i": 0, "s": "warm"})
    for rep in range(REPEAT):
        for name, routes in SCEN.items():
            for n in (1, 5, 20):
                s = f"{name[:2]}{n}r{rep}"
                reqs = [(routes[k % len(routes)], k, s) for k in range(n)]
                res = fire(a, reqs)
                bad = [k for k, v in res.items() if v[0] != 200]
                time.sleep(1.0)
                sc = score(a, reqs, res, [(k, s) for k in range(n)])
                sc.update(scenario=name, n=n, rep=rep, http_errors=len(bad))
                OUT.append(sc)
                print(f"{name:24s} N={n:2d} FOUND {sc['found']}/{sc['exp']} WRONG {sc['wrong']} norun {sc['missing_runs']} content {sc['content']} foreign {sc['foreign_content']} httperr {len(bad)}", flush=True)
                for d in sc["wrong_details"]: print("     ", d)
    ov = a.dash("/api/overview"); print("warnings:", json.dumps(ov["warnings"])[:800])
    bgruns = [r for r in all_runs(a) if any(e["port"] in (9188, 9189) for e in r["external"])]
    print("runs crediting bg ports:", len(bgruns))
finally:
    a.stop()
    if fk: fk.terminate()
json.dump(OUT, open(BB + f"/results/conc_{MODE}.json", "w"), indent=1)
