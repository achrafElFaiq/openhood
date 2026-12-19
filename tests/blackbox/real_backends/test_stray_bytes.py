"""One line that calls an LLM through LangChain (the compliance assistant's way): what is shown as sent must be what the server got."""
from lib import *
for n in (1, 2, 3):
  for who, py in (("compliance's libraries", PY["compliance"]), ("shared libraries", SHARED)):
    d = work("stray"); log = stub(20344, d); e = {**BASE, "SRV": "http://127.0.0.1:20344", "OH_PORT": "20343", "OPENHOOD_DATA": d + "/oh_data", "PYTHONPATH": HERE + "/ohpath"}
    must_be_free(20342, 20343); a = subprocess.Popen([py, "-B", "-m", "uvicorn", "nul_app:app", "--port", "20342", "--log-level", "warning", "--loop", "asyncio"], cwd=HERE + "/small", env=e, stdout=open(d + "/app.log", "w"), stderr=subprocess.STDOUT); procs.append(a); wait_port(20342, a); ready(20343)
    for _ in range(4): http(20342, "GET", "/llm")
    R, X = runs(20343, 4); W = [w["out"] for r in R for c in saved(20343, r["id"])["calls"] for w in (c["detail"] or {}).get("wire", [])]
    check(f"run {n}, {who}: 4 calls, no byte that the server did not get", (4, 0), (len(W), sum(w.count("\0") for w in W))); print("     ", [(repr(w[:12]), repr(w[-8:]), "\r" in w) for w in W])
    for p in procs[-2:]: stop(p)
finish("stray_bytes")
