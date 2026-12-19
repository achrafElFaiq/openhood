"""The smallest app for each suspected defect, 3 fresh starts each, with uvicorn's asyncio loop and its default (uvloop when installed)."""
from common import *
from concurrent.futures import ThreadPoolExecutor
def once(a):
    loop, i = a
    with Env(f"t5_{loop}{i}", 20240 + i * 10 + (5 if loop == "auto" else 0), plain=False, proj="proj_min", args=("--loop", loop)) as e:
        c = ready(e); U = f"http://127.0.0.1:{e.app}"
        for u in ("/reuse?q=one", "/reuse?q=two", "/reuse?q=three", "/two?q=x", "/two?q=x&plain=1", "/local", "/stream?q=MKs a b"): assert c.get(U + u).status_code == 200
        big = c.get(U + "/reuse?q=MKbig [long=30000]").text
        D = f"http://127.0.0.1:{e.dash}"; live = []            # the same call, started from the dashboard
        rt = [r["full_path"] for r in c.get(D + "/api/routes").json()["routes"]].index("/reuse")
        j = c.post(D + "/api/run", json={"route": f"route:{rt}", "method": "GET", "path": "/reuse", "query": "q=MKbig+[long=30000]", "headers": [], "body": ""}).json()["id"]
        while True:
            x = c.get(D + f"/api/run?id={j}&since={len(live)}").json(); live += x["events"]
            if x["done"]: break
        with c.stream("GET", U + "/slow") as s:
            for k, _ in enumerate(s.iter_text()):
                if k == 3: break
        settle(e, 10); e.live = max([len(str(q.get("back") or q.get("text") or q.get("data") or "")) for q in live if q.get("t") == "wire"] or [0]); e.keys = [{a: (b if not isinstance(b, str) else len(b)) for a, b in q.items()} for q in live if q.get("t") == "wire"][:3]; (e.w / "live.json").write_text(json.dumps(e.keys))
        assert len(big) > 60000; rs = load(e); print((e.w / "on.out").read_text()) if i == 0 else None
        return loop, i, rs, [t["user"] for t in e.truth()]
out = []
for loop in ("asyncio", "auto"):
    with ThreadPoolExecutor(3) as ex: out += ex.map(once, [(loop, i) for i in range(3)])
for loop, i, rs, got in out:
    n = f"minimal {loop} start {i + 1}"; wire = lambda r: [w for q in r["calls"] for w in q["detail"].get("wire", [])]
    check(f"{n}: the model got one/two/three (test sanity)", ["one", "two", "three"], got[:3])
    check(f"{n}: /reuse called 3 times, runs with an external call", [1, 1, 1], [len(r["ext"]) for r in rs[:3]])
    if loop == "asyncio":
        check(f"{n}: /reuse Sent starts with POST", [True] * 3, [bool(wire(r)) and wire(r)[0]["out"].startswith("POST") for r in rs[:3]])
        check(f"{n}: /stream has one row in External calls", 1, len(wire(rs[6])))
    for k, what in ((3, "gzip replies"), (4, "plain replies")):
        b = "".join(str(w.get("back")) for w in wire(rs[k]))
        check(f"{n}: /two ({what}) Received holds both replies", (True, True), ("echo: x first" in b, "echo: x second" in b))
    check(f"{n}: /local has no external call", (0, []), (len(rs[5]["ext"]), [(w.get("host"), w.get("out")) for w in wire(rs[5])]))
    b = "".join(str(w.get("back")) for w in wire(rs[7]))
    if loop == "asyncio": check(f"{n}: a 60 KB reply is in Received, whole (limit in the documentation: about 256 KB)", 60000, b.count(" x") * 2)
    q = next((q for q in rs[9]["calls"] if q["items"] is not None), {})
    check(f"{n}: the client left after 4 of 40 items: run marked stopped (test sanity: items < 40)", (True, 1), ((q.get("items") or 0) < 40, rs[9]["stopped"]))
save("t5")
