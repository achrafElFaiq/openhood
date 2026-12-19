"""The compliance assistant: 14 requests one after the other, openhood against an independent recorder, the stand-ins' log and the client."""
from scen_compliance import *; from truth import *
d = work("compliance"); log = stub(20304, d); database(20305, d); E = env(20304, 20305); A, G = {}, {}
for mode, port in (("plain", 20300), ("truth", 20301), ("openhood", 20302)):
    p = app("compliance", mode, port, d, E, oh=20303)
    if mode == "openhood": ready(20303)
    A[mode], G[mode] = play(port, log)
    if mode != "openhood": stop(p)
for rid, *_ in SCEN: check(f"{rid}: same answer with and without openhood", A["plain"][rid], A["openhood"][rid]); check(f"{rid}: same outside requests with and without openhood", [x["request"] for x in G["plain"][rid]], [x["request"] for x in G["openhood"][rid]], ok=sorted(map(str, (x["request"] for x in G["plain"][rid]))) == sorted(map(str, (x["request"] for x in G["openhood"][rid]))))
R, X = runs(20303, 13); T = Truth(d + "/truth.jsonl"); F = [saved(20303, r["id"]) for r in R]
check("every call of a project route is a run, an unknown address is not", [x[2] for x in SCEN if x[0] != "no-route"], [r["path"] for r in R])
for (rid, m, path, body), r, s in zip(SCEN, R, F):
    code, ans = A["openhood"][rid]; compare(check, rid, T, rid, s, G["openhood"][rid], 20304, strict_count="down" not in rid)
    check(f"{rid}: status", 200 if rid == "stream-down" else code, r["status"])
    check(f"{rid}: input", {"body": body} if body else None, json.loads(r["input"]) if r["input"] else None)
    if rid not in ("llm-down", "stream-down"): check(f"{rid}: output", ans, s["run"]["output"] if isinstance(ans, str) else json.loads(s["run"]["output"]))
    if rid == "llm-down": check("llm-down: output of a 500", ans, s["run"]["output"], unspecified=True)
    check(f"{rid}: labels", {"refused": ("JSON", "Validation error"), "llm-down": ("ChatRequest", "Nothing")}.get(rid, ("ChatRequest" if body else "Nothing", "Stream" if "stream" in rid else "ChatResponse" if body else "JSON")), (r["input_label"], r["output_label"]), unspecified=rid in ("refused", "llm-down"))
by = {x[0]: s for x, s in zip(SCEN, F)}
pg = {rid: sum(e["times"] for e in by[rid]["external"] if e["port"] == 20305) for rid in by}
check("database calls per request", {"ready": 1, "stats": 1, "research": 1, "critic": 1, "fallback": 2, "stream": 1}, {k: v for k, v in pg.items() if v})
src = open(os.path.join(HERE, "apps/compliance/src/infrastructure/store/postgres_store.py")).read().split("\n"); c = by["research"]["calls"]; e = next(x for x in by["research"]["external"] if x["port"] == 20305); st = next(x for x in c if x["step"] == e["step"])
check("the database address is on the line that runs the query", ("PostgresRegulationRepository.retrieve", "await cur.execute("), (st["qualname"], src[st["line"] + e["line_offset"] - 1].strip()))
w = [(c["detail"]["wire"][0]["out"], c["detail"]["wire"][0]["back"]) for c in by["chitchat"]["calls"] if (c["detail"] or {}).get("wire")]
check("sent and received content of the LLM calls", [("POST /v1/chat/completions", "Bonjour", "chitchat"), ("POST /v1/chat/completions", "Bonjour", "Bonjour, comment")], [(o[:25], "Bonjour" if "Bonjour" in o else "", k if k in b else b) for (o, b), k in zip(w, ("chitchat", "Bonjour, comment"))])
over = [c for c in by["research"]["calls"] if "_ground_article" in c["qualname"]]; check("three calls that overlap have the same number", 1, len({c["order_no"] for c in over}))
check("made-up key and passwords are nowhere in the database file", 0, sum(k in open(X["file"], "rb").read() for k in (b"sk-or-v1-madeup", b"madeup-db-pass", b"lf-madeup")))
shown = by["research"]["calls"][0]["output"]; check("a returned object is shown with all its fields (ChatResponse has 8)", ["answer", "citations", "fallback_attempted", "final_report", "regulations", "retry_count", "route", "thread_id"], [k for k in ("answer", "citations", "fallback_attempted", "final_report", "regulations", "retry_count", "route", "thread_id") if k + "=" in shown])
e = by["llm-down"]["errors"]; check("llm-down: one error, not handled, from classify_intent", [("openai.InternalServerError", None, 1)], [(x["exception"], x["caught_step"], x["escaped"]) for x in e])
K = http(20303, "GET", "/api/known?route=0")[1]; chat = next(r["id"] for r in K["routes"] if r["path"] == "/chat"); K = http(20303, "GET", f"/api/known?route={chat}")[1]
tot, calls = Counter(), Counter()
for x in SCEN:
    if x[2] == "/chat": n = {bare(k.split(":")[1]): v for k, v in T.names(x[0]).items()}; tot.update(n.keys()); calls.update(n)
check("map of /chat: each function once, with the number of requests it ran in", {}, diff(tot, Counter({bare(f["qualname"]): f["runs"] for f in K["functions"]})))
f = next(f for f in K["functions"] if "_ground_article" in f["qualname"]); P = http(20303, "GET", f"/api/function?id={f['id']}&route={chat}")[1]; json.dump(P, open(d + "/function.json", "w"), indent=1)
finish("compliance")
