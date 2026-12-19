"""Every route twice, one request at a time (first use of a connection, then a reused one). Usage: t1_routes.py asyncio|uvloop"""
import sys
from common import *
from cases import cases
loop = sys.argv[1]
with Env(f"t1_{loop}", 20200 if loop == "asyncio" else 20210, args=("--loop", loop)) as e:
    c = ready(e); port = {"oa": e.oa, "an": e.an}; plan = []
    for rnd in (1, 2):
        for k, cs in enumerate(cases(f"MK{rnd}x00")):
            path, body, fns, ext, http = cases(f"MK{rnd}x{k:02}" if "human" not in cs[0] else f"MK{rnd}xHH")[k]
            got = []
            for p in (e.app, e.plain):
                r = c.post(f"http://127.0.0.1:{p}{path}", json=body); got.append((r.status_code, r.headers.get("content-type"), r.text))
            check(f"{loop} r{rnd} {path.split('?')[0]}#{k}: same answer without openhood", got[1], got[0])
            plan.append((rnd, k, path, body, fns, ext, http, got[0]))
    settle(e, len(plan)); runs = load(e); truth = e.truth()
    check(f"{loop}: one saved run per request", len(plan), len(runs))
    for x, (rnd, k, path, body, fns, ext, http, got) in zip(runs, plan):
        n = f"{loop} r{rnd} {path.split('?')[0]}#{k}"
        check(f"{n}: status saved", got[0], x["status"]); check(f"{n}: functions", dict(sorted(fns.items())), names(x))
        if body: check(f"{n}: input saved", True, all(q in x["input"] for q in body.get("prompts", [body.get("prompt")])))
        check(f"{n}: output saved", True, (json.loads(x["output"]) == json.loads(got[2])) if "json" in got[1] else got[2].strip()[:40] in str(x["output"]))
        want = {f: sorted([port[v[0]]] * v[1]) for f, v in ext.items()}; have = {}
        step = {q["step"]: q["name"] for q in x["calls"]}
        for q in x["ext"]: have.setdefault(step[q["step"]], []).append(q["port"])
        # ground truth of the test itself: the model server really got these requests (twice: with and without openhood)
        marks = f"MK{rnd}xHH" if "human" in path else f"MK{rnd}x{k:02}"
        if body: check(f"{n}: the model was really called (test sanity)", 2 * http, sum(marks in t["marks"] for t in truth))
        check(f"{n}: external calls, by function", want, {f: sorted(v) for f, v in have.items()})
        for f, (_, _, times) in ext.items():
            if times and have.get(f): check(f"{n}: times the line reached out", times, sum(q["times"] for q in x["ext"] if step[q["step"]] == f))
        wires = [w for q in x["calls"] for w in q["detail"].get("wire", [])]
        sync = path.split("?")[0] in ("/openai/chat", "/openai/stream-sync", "/openai/pool", "/openai/to-thread", "/anthropic/chat", "/lc/sync", "/lc/batch", "/graph/sync")
        if http and have and (loop == "asyncio" or sync):
            out, back = "".join(str(w.get("out")) for w in wires), "".join(str(w.get("back")) for w in wires)
            check(f"{n}: Sent holds every request", http, out.count("POST /v1/"))
            check(f"{n}: Received holds every reply", http, back.count("HTTP/1.1 "))
            check(f"{n}: every row of External calls holds an HTTP request", [], [(w["line"], w.get("out")) for w in wires if "POST /v1/" not in str(w.get("out"))])
            check(f"{n}: the address in the request is the one shown", True, all(f":{port[next(iter(ext.values()))[0]]}" in str(w.get("out")) for w in wires if "POST" in str(w.get("out"))))
            check(f"{n}: Authorization hidden", True, "sk-" not in out)
            if http == sum(v[2] or 99 for v in ext.values()) == 1:
                b = str(wires[0]["out"]).split("\n\n", 1)[-1]
                check(f"{n}: Sent is HTTP, then formatted JSON", (True, True), (str(wires[0]["out"]).startswith("POST"), b.startswith("{\n")))
    check(f"{loop}: keys nowhere in the saved files", [], leaked(e))
    # map: "N runs" of a function is read as: requests in which it ran (the documentation can also be read as: its calls)
    tot = {}
    for q in plan:
        for f in q[4]: tot[f] = tot.get(f, 0) + 1
    known = {}
    for f in c.get(f"http://127.0.0.1:{e.dash}/api/known?route=0").json()["functions"]: known[f["qualname"]] = max(known.get(f["qualname"], 0), f["runs"])
    check(f"{loop}: Map 'N runs' per function", dict(sorted(tot.items())), dict(sorted(known.items())))
    check(f"{loop}: app printed no error", True, "Traceback" not in (e.w / "on.out").read_text())
save(f"t1_{loop}")
