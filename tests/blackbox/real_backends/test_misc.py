"""The smallest apps for what GPT Researcher showed. Each is started and called 3 times."""
from lib import *
KEY = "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"
def go(cwd, target, d, **extra):
    must_be_free(20345, 20346); a = subprocess.Popen([SHARED, "-B", "-m", "uvicorn", target, "--port", "20345", "--log-level", "warning"], cwd=cwd, env={**BASE, "OH_PORT": "20346", "OPENHOOD_DATA": d + "/oh_data", "SERVICE_KEY": KEY, **extra}, stdout=open(d + "/app.log", "w"), stderr=subprocess.STDOUT); procs.append(a); wait_port(20345, a); ready(20346); return a
for n in (1, 2, 3):
    d = work("misc"); a = go(HERE + "/small", "misc_app:app", d); ans = {p: http(20345, "GET", "/" + p) for p in ("drain", "handled", "key", "worker")}; s = {r["path"][1:]: saved(20346, r["id"]) for r in runs(20346, 4)[0]}
    by = lambda p: {c["step"]: c["qualname"] for c in s[p]["calls"]}; er = lambda p: [(e["exception"], by(p).get(e["caught_step"])) for e in s[p]["errors"]]
    check(f"run {n}: a ValueError caught by the caller is handled by it", [("ValueError", "handled")], er("handled"))
    check(f"run {n}: a StopAsyncIteration caught by the caller is handled by it", [("StopAsyncIteration", "drain")], er("drain"))
    shown = [c["qualname"] for c in s["key"]["calls"] if KEY in json.dumps([c["output"], c["detail"]])]; check(f"run {n}: the value returned by get_api_key() (`return api_key`) is hidden", [], shown)
    w = next(c for c in s["worker"]["calls"] if c["qualname"] == "worker"); check(f"run {n}: a task still running when the request ends: the lines it ran", True, bool((w["detail"] or {}).get("lines")), unspecified=True); stop(a)
    for nested in (False, True):                # a project with its engine beside the backend, as GPT Researcher
        d = work("nested"); P = d + "/project"; os.makedirs(P + "/backend/server"); os.makedirs(P + "/engine")
        open(P + "/pyproject.toml", "w").write('[project]\nname = "p"\nversion = "1"\n'); open(P + "/engine/__init__.py", "w").write(""); open(P + "/engine/core.py", "w").write("def think(x):\n    return x + 1\n")
        for f in ("backend/__init__.py", "backend/server/__init__.py"): open(f"{P}/{f}", "w").write("")
        if nested: open(P + "/backend/requirements.txt", "w").write("fastapi\n")
        open(P + "/backend/server/app.py", "w").write("import os\nfrom fastapi import FastAPI\nfrom engine.core import think\nfrom openhood import openhood\napp = FastAPI()\n@app.get('/t')\ndef t():\n    return think(1)\nopenhood(app, port=int(os.environ['OH_PORT']))\n")
        a = go(P, "backend.server.app:app", d); http(20345, "GET", "/t"); x = saved(20346, runs(20346, 1)[0][0]["id"]); root = http(20346, "GET", "/api/graph")[1]["root"]
        check(f"run {n}: project folder and functions, {'with' if nested else 'without'} a backend/requirements.txt", ("project", ["t", "think"]), (os.path.relpath(os.path.realpath(root), os.path.realpath(d)), [c["qualname"] for c in x["calls"]])); stop(a)
finish("misc")
