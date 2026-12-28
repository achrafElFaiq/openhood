import json, collections
R = []
for f in ["core", "robust", "warmup", "followup", "followup2"]:
    for r in json.load(open(f"results/{f}.json")):
        if r["aspect"].startswith("C-level: queries made from threads"):
            r["actual"] = "only f_par() recorded; par_one()/par_two() absent; 0 external calls"
        if r["aspect"].startswith("dashboard port taken + next port = app port"):
            r["actual"] = "openhood took port 9118 (the app's port); uvicorn: [Errno 48] address already in use; app process exits"
        if r["aspect"].startswith("errors: handled error line"):
            r["actual"] = "error record has no line field; its 'statement' is the whole try block: try: int(\"abc\") ... except ValueError: return \"recovered\""
        R.append(r)
first = [("responses identical with and without openhood (status, headers, body) over 16 requests","no diffs","no diffs",True),
 ("under pytest: no dashboard port opened","port closed","port closed",True),
 ("under pytest: app responses unchanged","no diffs","no diffs",True),
 ("under pytest: nothing saved","no files","no files",True),
 ("pytest switch (PYTEST_CURRENT_TEST env set): dashboard off, app works","dashboard closed, 200","closed, 200",True),
 ("pytest switch (module named `pytest` imported, PYTEST_CURRENT_TEST not set): dashboard off","dashboard closed","dashboard OPEN, app 200",False)]
for a,e,ac,ok in first: R.append(dict(aspect=a, expected=e, actual=ac, ok=ok))
R = [r for r in R if r["aspect"] not in {"nosave", "port", "main"}]
npass = sum(r["ok"] for r in R); nfail = len(R) - npass
def esc(s): return str(s).replace("|", "\\|").replace("\n", " ")[:220]
L = ["# openhood black-box test report", "", "Date: 2026-12-18. Tested only from the outside: the spec documents and the HTTP endpoints. No openhood source or tests were read.", "",
 "Environment: Python 3.12.12, fastapi 0.136.3, uvicorn 0.49.0, httpx 0.28.1, requests 2.33.1. Each app ran as its own uvicorn process. External services were local fakes: HTTP echo on 9150, raw TCP echo `ACK:<data>` on 9120-9149 and 9160-9189. The C-level stand-in driver (`apps/cdriver.py`) sends and receives through libc `send()`/`recv()` via ctypes on the socket fd and exposes `fileno()`.", "",
 f"## Summary: {npass} functional checks passed, {nfail} failed, plus the concurrency table (section 2)", "",
 "## 1. Functional checks", "", "| # | Aspect | Expected | Actual | Result |", "|---|---|---|---|---|"]
for k, r in enumerate(R, 1):
    L.append(f"| {k} | {esc(r['aspect'])} | {esc(r['expected'])} | {esc(r['actual'])} | {'PASS' if r['ok'] else '**FAIL**'} |")
def agg(path):
    d = collections.OrderedDict()
    for x in json.load(open(path)):
        v = d.setdefault((x["scenario"], x["n"]), [0, 0, 0, 0])
        v[0] += x["found"]; v[1] += x["exp"]; v[2] += x["wrong"]; v[3] += x["missing_runs"]
    return d
M, S, B = agg("results/conc_main.json"), agg("results/conc_seq.json"), agg("results/conc_bg.json")
desc = {"a_py_httpx": "(a) httpx sync (Python networking)", "a_py_socket": "(a) raw Python socket, own port per request", "a_async_shared_client": "(a) one shared httpx.AsyncClient across requests",
 "b_c_own_conn": "(b) C-level send/recv, own connection, own port per request", "c_pool_shared": "(c) C-level, shared pool of 3 connections reused across requests",
 "d_bg_mixed": "(d) background thread sending on its own C and Python connections during mixed requests", "e_c_fast_x10": "(e) 10 very fast C-level queries per request",
 "f_two_threads": "(f) one request, two C-level calls in two parallel threads", "g_mixed": "(g) mixed routes (all of the above) at the same time"}
L += ["", "## 2. Concurrency", "",
 "FOUND = expected external calls shown on the right run, at the right function, line and address, over expected calls. Each connect and each query counts, summed over repeats. WRONG = calls shown on a run that did not make them, or on a line or address that did not make them (must be 0).",
 "Concurrent: all N requests released at once by a barrier, 3 repeats. Sequential baseline: the same requests one after another with no pause, 2 repeats.", "",
 "| Scenario | N | Concurrent FOUND | Concurrent WRONG | Sequential FOUND | Sequential WRONG |", "|---|---|---|---|---|---|"]
for k, v in M.items():
    s = S.get(k)
    L.append(f"| {desc[k[0]]} | {k[1]} | {v[0]}/{v[1]} ({100*v[0]/v[1]:.0f}%) | {v[2]} | " + (f"{s[0]}/{s[1]} ({100*s[0]/s[1]:.0f}%) | {s[2]}" if s else "- | -") + " |")
for k, v in B.items():
    L.append(f"| {desc[k[0]]} | {k[1]} | {v[0]}/{v[1]} ({100*v[0]/v[1]:.0f}%) | {v[2]} | - | - |")
open("REPORT.md", "w").write("\n".join(L) + "\n" + open("report_tail.md").read())
print(npass, nfail)
