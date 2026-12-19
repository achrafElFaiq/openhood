"""GPT Researcher: 24 requests and a WebSocket, openhood against an independent recorder, the stand-ins' log and the client."""
from scen_gptr import *; from truth import *
import re; PROJECT[0] = "gptr"
d = work("gptr"); log = stub(20334, d); A, G, W = {}, {}, {}
def norm(x): x = json.dumps(x, ensure_ascii=False) if not isinstance(x, str) else x; return re.sub(r"docs-\w+", "docs", re.sub(r"2033[0-3]", "PORT", re.sub(r"\b1\d{12}\b", "MS", re.sub(r"task_\d{10}", "task_S", x))))
def ws(port): return json.loads(subprocess.run([PY["gptr"], "-B", os.path.join(HERE, "ws_client.py"), str(port)], env=BASE, capture_output=True, text=True, timeout=60).stdout or "null")
for mode, port in (("plain", 20330), ("truth", 20331), ("openhood", 20332)):
    p = app("gptr", mode, port, d, {**env(20334, d, mode), "OH_ROOT": os.path.join(HERE, "apps/gptr")}, oh=20333)
    if mode == "openhood": print("dashboard ready after", ready(20333), "s")
    A[mode], G[mode] = play(port, log); W[mode] = ws(port); time.sleep(1)
    if mode != "openhood": stop(p)
def same(a): a = [a[0], a[1]]; return (a[0], sorted(norm(a[1])) if isinstance(a[1], dict) and "visited_urls" in str(a[1]) else norm(a[1]))
for rid, *_ in SCEN:
    check(f"{rid}: same answer with and without openhood", same(A["plain"][rid]), same(A["openhood"][rid])); check(f"{rid}: as many outside requests with and without openhood", len(G["plain"][rid]), len(G["openhood"][rid]))
check("WebSocket: same messages with and without openhood", W["plain"], W["openhood"])
R, X = runs(20333, 24); T = Truth(d + "/truth.jsonl"); F = [saved(20333, r["id"]) for r in R]
json.dump({"ans": A, "got": G, "runs": R, "full": F, "ws": W}, open(d + "/dump.json", "w"), ensure_ascii=False, indent=1)
check("every call of a project route is a run (a static file is not one)", [x[2].split("?")[0] for x in SCEN if x[0] != "static"] + ["/ws"], [r["path"] for r in R])
ids = [x[0] for x in SCEN if x[0] != "static"] + ["ws"]; body = {x[0]: x[3] for x in SCEN}
for rid, r, s in zip(ids, R, F):
    compare(check, rid, T, rid, s, G["openhood"].get(rid), 20334, strict_count=rid not in ("report", "report-bg"), after=("WebSocketManager.start_sender",))      # start_sender ends after the request: see test_misc
    if rid == "ws": continue
    code, ans = A["openhood"][rid]; check(f"{rid}: status", code, r["status"]); out = s["run"]["output"]
    if isinstance(ans, dict): check(f"{rid}: output", ans, json.loads(out) if out else None)
    if isinstance(body[rid], dict): check(f"{rid}: input", {"body": body[rid]}, {k: v for k, v in json.loads(r["input"]).items() if k == "body"})
by = dict(zip(ids, F)); raw = open(X["file"], "rb").read(); check("made-up keys are nowhere in the database file", 0, sum(k in raw for k in (b"madeupAAAA", b"tvly-madeup")))
e = [(x["exception"], next((c["qualname"] for c in by["report"]["calls"] if c["step"] == x["caught_step"]), None)) for x in by["report"]["errors"]]; check("report: the end of the LLM stream is handled by stream_response, the missing PDF library by write_md_to_pdf", [("StopAsyncIteration", "GenericLLMProvider.stream_response"), ("OSError", "write_md_to_pdf")], e)
for rid in ids: print(f'{rid:13}', {k: next(r for i, r in zip(ids, R) if i == rid)[k] for k in ("status", "input_label", "output_label", "calls", "duration_us")}, [(e["exception"], e["caught_step"] is not None, e["escaped"]) for e in by[rid]["errors"]])
finish("gptr")
