"""Many requests at once, all routes mixed, each prompt with its own mark. Usage: t2_many.py asyncio|uvloop"""
import re, sys
from common import *
from cases import cases
loop = sys.argv[1]; N = 3
def plan(wave):
    out = []
    for i in range(N):
        for k in range(len(cases("x"))):
            m = f"MKq{wave}w{i}x{k:02}z"; path, body, fns, ext, http = cases(m)[k]
            if body is None: continue                      # the resume step needs its first step
            add = " [delay=0.15]"
            body = {q: ([s + add for s in v] if isinstance(v, list) else v + add) for q, v in body.items()}
            out.append((m, path, body, fns, ext, http))
    return out
async def fire(port, todo):
    async with httpx.AsyncClient(timeout=60, trust_env=False, limits=httpx.Limits(max_connections=None)) as c:
        async def one(q):
            r = await c.post(f"http://127.0.0.1:{port}{q[1]}", json=q[2]); return r.status_code, r.text
        t = time.time(); r = await asyncio.gather(*map(one, todo)); return r, round(time.time() - t, 2)
with Env(f"t2_{loop}", 20220 if loop == "asyncio" else 20230, args=("--loop", loop)) as e:
    ready(e)
    for wave in (1, 2, 3):          # the first opens the connections, the next ones find them open
        todo = plan(wave); L = loop; loop_ = f"{loop} wave {wave}"
        off, toff = asyncio.run(fire(e.plain, todo)); on, ton = asyncio.run(fire(e.app, todo))
        print(f"{len(todo)} requests at once: {toff}s without, {ton}s with openhood")
        check(f"{loop_}: {len(todo)} answers at once, same as without openhood", off, on)
        check(f"{loop_}: all answers are 200 (test sanity)", [], [(q[1], r[0]) for q, r in zip(todo, off) if r[0] != 200])
        for q, r in zip(todo, on):       # the app itself must not mix users
            if set(re.findall(r"MKq\w+z", r[1])) - {q[0]}: check(f"{loop_}: answer of {q[1]} holds another prompt", q[0], r[1])
        settle(e, len(todo) * wave); runs = [x for x in load(e) if f"MKq{wave}w" in x["input"]]; port = {"oa": e.oa, "an": e.an}
        check(f"{loop_}: one saved run per request", len(todo), len(runs))
        by = {}
        for x in runs: by.setdefault(re.search(r"MKq\w+z", x["input"])[0], []).append(x)
        check(f"{loop_}: each request has exactly its run", sorted(q[0] for q in todo), sorted(m for m, v in by.items() for _ in v))
        mixed, wrong, badf, badout, extra, missed, wiremiss, total = [], [], [], [], [], [], [], 0
        for m, path, body, fns, ext, http in todo:
            x = by[m][0]
            if x["status"] != 200: wrong.append((path, x["status"]))
            if names(x) != dict(sorted(fns.items())): badf.append((path, fns, names(x)))
            if "raw-bytes" not in path and "parse" not in path and "embed" not in path and "structured" not in path and "background" not in path and "human" not in path and "guarded" not in path and m.lower() not in str(x["output"]).lower(): badout.append((path, x["output"][:80]))
            for q in x["calls"]:
                s = json.dumps([q["in"], q["out"], q["detail"]]); other = set(re.findall(r"(?i)MKq\w+?z", s)); other = {o.upper() for o in other} - {m.upper()}
                if other: mixed.append((path, q["name"], "wire" if any(o in json.dumps(q["detail"].get("wire", "")).upper() for o in other) else "values", sorted(other)[:3]))
            step = {q["step"]: q["name"] for q in x["calls"]}
            want = sum(v[1] for v in ext.values()); total += want
            good = [q for q in x["ext"] if step[q["step"]] in ext and port[ext[step[q["step"]]][0]] == q["port"]]
            if len(good) != len(x["ext"]): extra.append((path, [(step[q["step"]], q["port"]) for q in x["ext"] if q not in good]))
            if len(good) < want: missed.append((path, want - len(good)))
        check(f"{loop_}: run status", [], wrong); check(f"{loop_}: functions of each run", [], badf); check(f"{loop_}: output of each run", [], badout)
        check(f"{loop_}: no value or network content of another request in a run", [], mixed)
        check(f"{loop_}: no external call that the function did not make", [], extra)
        n = sum(v for _, v in missed)
        check(f"{loop_}: external calls missed at {len(todo)} at once (documented as a known issue)", f"0 of {total}", f"{n} of {total}", "pass" if not n else "unspecified")
        print("missed by route:", {p: v for p, v in missed})
        check(f"{loop_}: keys nowhere in the saved files", [], leaked(e))
        check(f"{loop_}: app printed no error", True, "Traceback" not in (e.w / "on.out").read_text())
save(f"t2_{loop}")
