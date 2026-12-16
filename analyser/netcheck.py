"""Which library calls make network requests: several static rules, scored against what really happened at runtime.

Ground truth: the program (its tests, or any command) is run with `netprobe` loaded; every socket connect / send /
DNS lookup is recorded with the project lines on the stack. The innermost project line is the call site that led to
the request. A library call site that ran without leading to one is a negative.

Rules use only facts: the call (from facts.py), the installed packages (their imports, compiled modules and declared
dependencies), and the code around the call.

    python -m analyser.netcheck <repo> [--cmd "pytest -q tests"] [--out report.json]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PROBE = Path(__file__).parent / "netprobe"

# ------------------------------------------------------------------------------------------- installed packages

_PKG_SCRIPT = r'''
import importlib.metadata as md, json, os, re, sys, sysconfig
NET_IMPORT = re.compile(r"^\s*(?:import\s+(?:socket|ssl|http\.client)\b|from\s+(?:socket|ssl|http\.client)\s+import|"
                        r"import\s+_socket|from\s+asyncio\s+import\s+.*\b(?:open_connection|open_unix_connection)\b)|"
                        r"\b(?:asyncio\.open_connection|loop\.create_connection|\.sock_connect)\(", re.M)
NET_LIBS = re.compile(rb"lib(?:ssl|crypto|pq|curl|mysqlclient|mariadb|grpc|nghttp2|zmq|rdkafka|mongoc|ssh2)\b")
pkgs = md.packages_distributions()
dists = {}
for d in md.distributions():
    name = (d.metadata["Name"] or "").lower().replace("_", "-")
    reqs = []
    for r in d.requires or []:
        if "extra ==" in r:
            continue
        m = re.match(r"\s*([A-Za-z0-9_.\-]+)", r)
        if m:
            reqs.append(m.group(1).lower().replace("_", "-"))
    files = [str(d.locate_file(f)) for f in (d.files or [])]
    net_src, net_bin = [], []
    for f in files:
        if f.endswith(".py"):
            try:
                t = open(f, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            if NET_IMPORT.search(t):
                net_src.append(os.path.basename(f))
        elif f.endswith((".so", ".pyd", ".dylib")):
            try:
                b = open(f, "rb").read()
            except OSError:
                continue
            if NET_LIBS.search(b) or b"connect" in b and b"getaddrinfo" in b:
                net_bin.append(os.path.basename(f))
    dists[name] = {"requires": reqs, "net_src": net_src[:5], "net_bin": net_bin[:5]}
print(json.dumps({"top": {k: [x.lower().replace("_", "-") for x in v] for k, v in pkgs.items()}, "dists": dists,
                  "stdlib": sorted(sys.stdlib_module_names)}))
'''

_STDLIB_NET = {"socket", "ssl", "http", "urllib", "ftplib", "smtplib", "poplib", "imaplib", "asyncio", "xmlrpc",
               "telnetlib", "nntplib", "socketserver", "_socket"}


def packages(python: str) -> dict:
    """For each top-level import name: is the package network code itself, and does its dependency closure contain some."""
    raw = json.loads(subprocess.run([python, "-c", _PKG_SCRIPT], capture_output=True, text=True, check=True).stdout)
    dists = raw["dists"]
    own = {d: bool(v["net_src"] or v["net_bin"]) for d, v in dists.items()}
    memo: dict[str, bool] = {}

    def closure(d: str, seen=frozenset()) -> bool:
        if d in memo:
            return memo[d]
        if d in seen or d not in dists:
            return False
        r = own[d] or any(closure(x, seen | {d}) for x in dists[d]["requires"])
        memo[d] = r
        return r

    out = {}
    for top, ds in raw["top"].items():
        ds = [d for d in ds if d in dists]
        if not ds:
            continue
        out[top] = {"dist": ds[0], "own": any(own[d] for d in ds),
                    "direct": any(own[d] or any(own.get(x, False) for x in dists[d]["requires"]) for d in ds),
                    "closure": any(closure(d) for d in ds),
                    "evidence": sorted({e for d in ds for e in dists[d]["net_src"] + dists[d]["net_bin"]})[:5]}
    for m in raw["stdlib"]:
        out.setdefault(m, {"dist": None, "own": m in _STDLIB_NET, "direct": m in _STDLIB_NET, "closure": m in _STDLIB_NET,
                           "evidence": ["stdlib"] if m in _STDLIB_NET else []})
    return out


# ------------------------------------------------------------------------------------------- ground truth

def run_probe(root: Path, python: str, cmd: list[str], timeout: int = 1800) -> dict:
    out = Path(tempfile.mkdtemp(prefix="netprobe-"))
    env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
    for ex in (".env.example", ".env.sample", "env.example"):      # example values; empty secrets get a placeholder
        if (root / ex).exists():
            for line in (root / ex).read_text(errors="ignore").splitlines():
                m = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", line)
                if m and m.group(1) not in env:
                    env[m.group(1)] = m.group(2).strip().strip("'\"") or "placeholder-not-a-real-key"
            break
    env.update(NETPROBE_ROOT=str(root), NETPROBE_OUT=str(out), PYTHONPATH=os.pathsep.join(filter(None, [str(PROBE), str(root), env.get("PYTHONPATH")])))
    if cmd and cmd[0] in ("python", "python3"):
        cmd = [python, *cmd[1:]]
    elif cmd and cmd[0] == "drive-fastapi":            # call every route of the app once
        cmd = [python, str(PROBE / "drive_fastapi.py"), *cmd[1:]]
    elif cmd and cmd[0] == "pytest":
        cmd = [python, "-m", "pytest", *cmd[1:]]
    try:
        p = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
        tail = (p.stdout + p.stderr).strip().splitlines()[-3:]
        code = p.returncode
    except subprocess.TimeoutExpired:
        tail, code = ["timed out"], None
    ran, io = set(), []
    for f in out.glob("*.json"):
        d = json.loads(f.read_text())
        ran |= {tuple(x) for x in d["ran"]}
        io += d["io"]
    shutil.rmtree(out, ignore_errors=True)
    return {"ran": ran, "io": io, "exit": code, "tail": tail}


# ------------------------------------------------------------------------------------------- features and rules

_URLISH = re.compile(r"^[a-z][a-z0-9+.-]*://|^[\w.-]+:\d{2,5}$", re.I)
_ENV_HINT = re.compile(r"(URL|URI|HOST|ENDPOINT|DSN|API_KEY|_KEY|TOKEN|PORT|CONN)", re.I)
_KW_HINT = {"url", "base_url", "api_base", "host", "port", "dsn", "conninfo", "endpoint", "api_key", "uri", "address"}
_OBJ_HINT = re.compile(r"(Client|Session|Connection|Cursor|Pool|Channel|Transport|Engine|Collection|Index|Bucket|Queue|"
                       r"Producer|Consumer|Chat\w*|LLM|Model|Embeddings?|Store|Database|DB|Redis|Socket|API)\b")
_VERB_HINT = re.compile(r"\.(a?invoke|a?stream|a?batch|create|send|request|get|post|put|patch|delete|execute|executemany|"
                        r"fetch\w*|query|search|similarity_search\w*|upsert|insert|find\w*|connect|publish|subscribe|"
                        r"embed\w*|complete|completions|chat|generate|retrieve|download|upload)$")


_FACTORY = {"connect", "compile", "cursor", "session", "client", "get_client", "build", "open"}


def _on_result(path: str) -> bool:
    """`httpx.AsyncClient().post().json`: the call before the last one was a request, so this one is on its answer."""
    segs = path.split(".")
    for seg in segs[:-1]:
        if seg.endswith("()"):
            name = seg[:-2]
            if name not in _FACTORY and _VERB_HINT.search("." + name) and not name[:1].isupper():
                return True
    return False


def features(facts: dict, pk: dict) -> list[dict]:
    """One row per library call site."""
    fn_hint: dict[str, bool] = {}
    for fid, f in facts["functions"].items():
        lit = any(l["kind"] in ("url", "env") and (l["kind"] == "url" or _ENV_HINT.search(l["value"])) for l in f["literals"])
        kw = any(k in _KW_HINT for c in f["calls"] for k in c["kwargs"])
        fn_hint[fid] = lit or kw
    cls_hint: dict[str, bool] = {}
    for cid, c in facts["classes"].items():
        cls_hint[cid] = any(fn_hint.get(m, False) for m in c["methods"])
    rows = []
    for fid, f in facts["functions"].items():
        owner_cls = fid.rsplit(".", 1)[0] if f["kind"] == "method" else None
        for c in f["calls"]:
            t = c["target"]
            if t["kind"] != "library" or not t["id"]:
                continue
            top = t["id"].split(".")[0].split("(")[0]
            p = pk.get(top, {"own": False, "direct": False, "closure": False, "evidence": []})
            path = t["id"]
            rows.append({
                "fn": fid, "file": f["file"], "line": c["line"], "callee": c["callee"], "target": path, "package": top,
                "pkg_own": p["own"], "pkg_direct": p["direct"], "pkg_closure": p["closure"],
                "on_object": "()." in path,                      # a method of an object made by the library
                "on_result": _on_result(path),                   # a method of what a request gave back
                "creates": c["creates"],
                "awaited": c["awaited"],
                "endpoint_hint": any(k in _KW_HINT for k in c["kwargs"]) or any(_URLISH.match((a or "").strip("'\"")) for a in c["args"])
                                 or fn_hint.get(fid, False) or (owner_cls is not None and cls_hint.get(owner_cls, False)),
                "object_hint": bool(_OBJ_HINT.search(path)),
                "verb_hint": bool(_VERB_HINT.search(path)),
            })
    return rows


RULES = {
    "R1  package or its dependencies contain network code": lambda r: r["pkg_closure"],
    "R2  package or a direct dependency contains network code": lambda r: r["pkg_direct"],
    "R3  R1 + method of a library object": lambda r: r["pkg_closure"] and r["on_object"],
    "R4  R3 + not a constructor": lambda r: r["pkg_closure"] and r["on_object"] and not r["creates"],
    "R5  R4 + awaited": lambda r: r["pkg_closure"] and r["on_object"] and not r["creates"] and r["awaited"],
    "R6  R4 + endpoint (URL/host/key) nearby": lambda r: r["pkg_closure"] and r["on_object"] and not r["creates"] and r["endpoint_hint"],
    "R7  R4 + client-like object name": lambda r: r["pkg_closure"] and r["on_object"] and not r["creates"] and r["object_hint"],
    "R8  R4 + request-like method name": lambda r: r["pkg_closure"] and r["on_object"] and not r["creates"] and r["verb_hint"],
    "R9  R2 + method of object + (awaited or request-like name)": lambda r: r["pkg_direct"] and r["on_object"] and (r["awaited"] or r["verb_hint"]),
    "R10 R1 + (client-like name or request-like name)": lambda r: r["pkg_closure"] and (r["object_hint"] or r["verb_hint"]),
}


def ladder(r: dict) -> tuple[int, list[str]]:
    """Confidence that a library call is an external call: each sign, weakest first, adds one level; the climb stops
    at the first sign missing. 0 = no sign."""
    steps = []
    if not r["pkg_closure"]:
        return 0, steps
    steps.append(f"{r['package']}: network code in the package or its dependencies")
    if not r["on_object"] or r["creates"] or r["on_result"]:
        return 1, steps
    steps.append("method of a library object, not a constructor")
    if not (r["verb_hint"] or r["object_hint"]):
        return 2, steps
    steps.append("request-like method" if r["verb_hint"] else "client-like object")
    if not (r["awaited"] or r["pkg_own"]):
        return 3, steps
    steps.append("awaited" if r["awaited"] else f"{r['package']} itself contains network code")
    if not r["endpoint_hint"]:
        return 4, steps
    steps.append("endpoint nearby (URL, host, key or endpoint env variable)")
    return 5, steps


def evaluate(rows: list[dict], truth: dict) -> dict:
    io_lines: dict[tuple, set] = {}
    for e in truth["io"]:
        if e["stack"]:
            f, l, _ = e["stack"][0]
            io_lines.setdefault((f, l), set()).add(e["detail"] or e["kind"])
    ran = truth["ran"]
    lines: dict[tuple, list] = {}
    for r in rows:
        lines.setdefault((r["file"], r["line"]), []).append(r)
    scored = {k: v for k, v in lines.items() if k in ran}
    result = {"library_call_lines": len(lines), "ran": len(scored), "made_requests": sum(k in io_lines for k in scored),
              "requests_outside_library_lines": sorted(f"{f}:{l}" for f, l in io_lines if (f, l) not in lines)[:20], "rules": {}}
    for name, rule in RULES.items():
        tp = fp = fn = tn = 0
        fps, fns = [], []
        for k, rs in scored.items():
            pred, real = any(rule(r) for r in rs), k in io_lines
            if pred and real:
                tp += 1
            elif pred:
                fp += 1
                fps.append(f"{k[0]}:{k[1]} {rs[0]['target']}")
            elif real:
                fn += 1
                fns.append(f"{k[0]}:{k[1]} {rs[0]['target']}")
            else:
                tn += 1
        prec = tp / (tp + fp) if tp + fp else None
        rec = tp / (tp + fn) if tp + fn else None
        result["rules"][name] = {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": prec, "recall": rec,
                                 "f1": 2 * prec * rec / (prec + rec) if prec and rec else None,
                                 "false_positives": fps[:8], "missed": fns[:8]}
    result["requests"] = [{"line": f"{f}:{l}", "to": sorted(map(str, v))[:3]} for (f, l), v in sorted(io_lines.items())]
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--python")
    ap.add_argument("--cmd", default="pytest -q -x --no-header -p no:cacheprovider")
    ap.add_argument("--out")
    a = ap.parse_args()
    root = Path(a.root).resolve()
    python = a.python or next((str(root / d / "bin/python") for d in (".venv", "venv", "env") if (root / d / "bin/python").exists()), sys.executable)
    from .model import build as build_model
    from .facts import build as build_facts
    from . import core
    graph = core.analyse(root, python=python, progress=False)
    facts = build_facts(root, build_model(root), graph)
    pk = packages(python)
    rows = features(facts, pk)
    truth = run_probe(root, python, a.cmd.split())
    res = evaluate(rows, truth)
    res.update(repo=root.name, command=a.cmd, exit=truth["exit"], output_tail=truth["tail"])
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    print(f"{root.name}: {res['ran']} of {res['library_call_lines']} library call lines ran, {res['made_requests']} made requests")
    for k, v in res["rules"].items():
        f = lambda x: "  -" if x is None else f"{x:4.0%}"
        print(f"  {k:62} precision {f(v['precision'])}  recall {f(v['recall'])}  (tp {v['tp']} fp {v['fp']} fn {v['fn']})")


if __name__ == "__main__":
    main()
