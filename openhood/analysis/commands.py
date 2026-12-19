"""Starting points from the commands that run the project, and everything reachable from them.

A command (``python main.py``, ``uvicorn pkg.app:app``, ``pytest``, a console script...) says which code Python runs first.
From there, what runs is followed through the code: a module that is loaded runs its top-level code and loads the modules
it imports; a function that runs runs what it calls, instantiates, passes on or returns; a function registered with a
library decorator in a loaded module is called by that library; a test runner collects the tests of the test files.
"""

from __future__ import annotations

import json
import re
import shlex
import tomllib
from collections import defaultdict
from pathlib import Path

FLOW = ("calls", "instantiates", "passes", "returns", "overridden_by")
WRAPPERS = {("uv", "run"), ("poetry", "run"), ("pipenv", "run"), ("pdm", "run"), ("rye", "run"), ("hatch", "run")}
SERVERS = {"uvicorn", "gunicorn", "hypercorn", "daphne", "granian"}
PY_OPTS_WITH_VALUE = {"-X", "-W", "-Q"}


# ------------------------------------------------------------------ commands -> starting points
def _module_id(g, name: str) -> str | None:
    mods = {n["id"] for n in g.nodes.values() if n["kind"] == "module"}
    if name in mods:
        return name
    ends = sorted((m for m in mods if m.endswith("." + name)), key=len)   # src layout: pkg -> src.pkg
    return ends[0] if ends else None


def _file_module(g, root: Path, path: str) -> str | None:
    p = (root / path).resolve()
    if p.is_dir():
        p = p / "__main__.py"
    return g.modules_by_file.get(str(p))


def _target(g, spec: str, app_dir: str | None = None) -> tuple[list[str], str | None]:
    """'pkg.mod:attr' -> starting ids (module, and the attribute when it is a function)."""
    mod, _, attr = spec.partition(":")
    if app_dir:
        mod = ".".join([*Path(app_dir).parts, mod])
    mid = _module_id(g, mod)
    if not mid:
        return [], f"module {mod} not found in the codebase"
    ids = [mid]
    attr = attr.split("(")[0]
    if attr and g.nodes.get(f"{mid}.{attr}", {}).get("kind") in ("function", "class"):
        ids.append(f"{mid}.{attr}")
    return ids, None


def _project_scripts(root: Path) -> dict[str, str]:
    try:
        data = tomllib.loads((root / "pyproject.toml").read_text())
    except Exception:
        return {}
    return {**data.get("project", {}).get("scripts", {}), **data.get("tool", {}).get("poetry", {}).get("scripts", {})}


def parse_command(g, root: Path, command: str) -> dict:
    """{command, kind, starts: [(id, how)], tests: [paths] | None, error}"""
    run = {"command": command, "kind": None, "starts": [], "tests": None, "error": None}
    try:
        tok = shlex.split(command)
    except ValueError as e:
        run["error"] = str(e)
        return run
    while tok and re.fullmatch(r"\w+=.*", tok[0]):                     # FOO=bar cmd
        tok = tok[1:]
    while len(tok) >= 2 and (Path(tok[0]).name, tok[1]) in WRAPPERS:  # uv run cmd
        tok = tok[2:]
    if not tok:
        run["error"] = "empty command"
        return run
    head, args = Path(tok[0]).name, tok[1:]

    def script(mid):
        run["kind"] = run["kind"] or "script"
        run["starts"].append((mid, "script"))

    if re.fullmatch(r"python[\d.]*|pypy[\d.]*", head):
        i = 0
        while i < len(args) and args[i].startswith("-") and args[i] not in ("-m", "-c"):
            i += 2 if args[i] in PY_OPTS_WITH_VALUE else 1
        if i >= len(args):
            run["error"] = "no script or module given"
        elif args[i] == "-c":
            run["error"] = "python -c is not supported"
        elif args[i] == "-m":
            mod, rest = (args[i + 1] if i + 1 < len(args) else ""), args[i + 2:]
            if mod in ("pytest", "py.test") or mod in SERVERS or mod in ("streamlit", "flask", "celery", "fastapi"):
                return parse_command(g, root, shlex.join([mod, *rest]))
            mid = _module_id(g, mod)
            if mid and _module_id(g, mod + ".__main__"):
                mid = _module_id(g, mod + ".__main__")             # python -m package runs package/__main__.py
            if mid:
                script(mid)
            else:
                run["error"] = f"module {mod} not found in the codebase"
        else:
            mid = _file_module(g, root, args[i])
            if mid:
                script(mid)
            else:
                run["error"] = f"file {args[i]} not found in the codebase"
        return run

    if head in ("pytest", "py.test"):
        run["kind"] = "tests"
        paths, skip = [], False
        for a in args:
            if skip:
                skip = False
            elif a.startswith("-"):
                skip = a in ("-k", "-m", "-c", "-p", "-o", "--rootdir", "--confcutdir")
            else:
                paths.append(a.split("::")[0])
        run["tests"] = paths or ["."]
        return run

    if head in SERVERS:
        run["kind"] = "server"
        app_dir = args[args.index("--app-dir") + 1] if "--app-dir" in args and args.index("--app-dir") + 1 < len(args) else None
        spec = next((a for a in args if re.fullmatch(r"[\w.]+:[\w.]+(\(.*\))?", a)), None)
        if not spec:
            run["error"] = "no module:app argument found"
            return run
        ids, err = _target(g, spec, app_dir)
        run["starts"] += [(i, "server") for i in ids]
        run["error"] = err
        return run

    if (head == "streamlit" and args[:1] == ["run"] and len(args) > 1 or head == "fastapi" and args[:1] in (["run"], ["dev"])
        and len(args) > 1):
        mid = _file_module(g, root, args[1])
        run["kind"] = "server"
        if mid:
            run["starts"].append((mid, "script" if head == "streamlit" else "server"))
        else:
            run["error"] = f"file {args[1]} not found in the codebase"
        return run

    if head in ("flask", "celery"):
        flag = "--app" if head == "flask" else "-A"
        alt = "-A" if head == "flask" else "--app"
        spec = next((args[k + 1] for k, a in enumerate(args[:-1]) if a in (flag, alt)), None)
        run["kind"] = "server" if head == "flask" else "worker"
        if not spec:
            run["error"] = f"no {flag} argument found"
            return run
        ids, err = _target(g, spec)
        run["starts"] += [(i, run["kind"]) for i in ids]
        run["error"] = err
        return run

    if head == "langgraph":
        run["kind"] = "server"
        try:
            graphs = json.loads((root / "langgraph.json").read_text()).get("graphs", {})
        except Exception:
            run["error"] = "langgraph.json not found"
            return run
        for spec in graphs.values():
            path, _, attr = str(spec).partition(":")
            mid = _file_module(g, root, path) if path.endswith(".py") else _module_id(g, path)
            if mid:
                run["starts"].append((mid, "server"))
                if g.nodes.get(f"{mid}.{attr}", {}).get("kind") == "function":
                    run["starts"].append((f"{mid}.{attr}", "server"))
        if not run["starts"]:
            run["error"] = "no graph of langgraph.json found in the codebase"
        return run

    # module:function or path.py:function -> that function alone (its file and imports are loaded first)
    if len(tok) == 1 and re.fullmatch(r"[\w./-]+:[\w.]+", tok[0]):
        mod, _, fn = tok[0].partition(":")
        mid = _file_module(g, root, mod) if mod.endswith(".py") else _module_id(g, mod)
        run["kind"] = "function"
        target = f"{mid}.{fn}" if mid else None
        if not target or g.nodes.get(target, {}).get("kind") not in ("function", "method"):
            run["error"] = f"function {tok[0]} not found in the codebase"
            return run
        run["starts"] += [(mid, "module"), (target, "function")]
        return run

    scripts = _project_scripts(root)
    if head in scripts:                                              # console script of the project
        run["kind"] = "script"
        ids, err = _target(g, scripts[head])
        run["starts"] += [(i, "script") for i in ids]
        run["error"] = err
        return run

    run["error"] = f"unknown command {head}"
    return run


def detect_commands(g, root: Path) -> list[str]:
    """Commands the project declares: console scripts, langgraph.json, Procfile, Dockerfile; else its __main__ scripts."""
    cmds = list(_project_scripts(root))
    if (root / "langgraph.json").exists():
        cmds.append("langgraph dev")
    for line in (root / "Procfile").read_text().splitlines() if (root / "Procfile").exists() else []:
        if ":" in line:
            cmds.append(line.split(":", 1)[1].strip())
    for df in [root / "Dockerfile", *root.glob("*.Dockerfile")]:
        if not df.exists():
            continue
        stages: list[dict] = [{}]
        for line in df.read_text().splitlines():
            if re.match(r"\s*FROM\s", line, re.I):
                stages.append({})
            m = re.match(r"\s*(CMD|ENTRYPOINT)\s+(.*)", line, re.I)
            if m:
                body = m.group(2).strip()
                try:
                    stages[-1][m.group(1).upper()] = json.loads(body) if body.startswith("[") else shlex.split(body)
                except Exception:
                    pass
        for st in stages:                                            # each image runs ENTRYPOINT + CMD
            parts = [*st.get("ENTRYPOINT", []), *st.get("CMD", [])]
            if parts and not (len(parts) == 1 and re.fullmatch(r"python[\d.]*|sh|bash", Path(parts[0]).name)):
                cmds.append(shlex.join(parts))
    if not cmds:
        for n in sorted(g.nodes.values(), key=lambda n: n.get("file", "")):
            if n["kind"] == "module" and n.get("main_block"):
                cmds.append(f"python {n['file']}" if not n["file"].endswith("__main__.py")
                            else f"python -m {n['id'].rsplit('.', 1)[0]}")
    return list(dict.fromkeys(cmds))


# ------------------------------------------------------------------ what runs
def _is_test_file(path: str) -> bool:
    name = Path(path).name
    return name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"


def follow(g, runs: list[dict]) -> dict:
    """Reachability from every run. Returns {links, coverage}; sets node["reached"] and node["runs"]."""
    out: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for (src, tgt, kind) in g.edges:
        if kind in FLOW:
            out[src].append((tgt, kind))
        elif kind == "imports" and g.nodes.get(tgt, {}).get("kind") == "module":
            out[src].append((tgt, "imports"))
    contains: dict[str, list[str]] = defaultdict(list)
    parent: dict[str, str] = {}
    for (src, tgt, kind) in g.edges:
        if kind == "contains":
            contains[src].append(tgt)
            parent[tgt] = src

    def module_of(nid):
        while nid in parent and g.nodes[nid]["kind"] != "module":
            nid = parent[nid]
        return nid

    lib_decorated = {src for (src, tgt, kind) in g.edges if kind == "decorated_by" and tgt.startswith("ext:")
                     and not g.nodes[tgt].get("stdlib")}
    lib_decorated |= {u["source"] for u in g.unresolved if u["kind"] == "decorated_by"}
    registers: dict[str, list[str]] = defaultdict(list)                     # module -> functions a library decorator registers
    for f in lib_decorated:
        if g.nodes.get(f, {}).get("kind") in ("function", "method", "class"):
            registers[module_of(f)].append(f)
    base_of: dict[str, list[str]] = defaultdict(list)
    lib_hooks = set()
    for (src, tgt, kind) in g.edges:
        if kind == "overridden_by":
            if src.startswith("ext:"):
                lib_hooks.add(tgt)
            else:
                base_of[tgt].append(src)
    modules = {n["id"] for n in g.nodes.values() if n["kind"] == "module"}
    main_of = {n["module"]: n["id"] for n in g.nodes.values() if n["kind"] == "main"}

    links: dict[tuple[str, str, str], None] = {}
    reached_by: dict[str, set[int]] = defaultdict(set)
    for i, run in enumerate(runs):
        rid = f"run:{i}"
        seen = {rid}
        stack: list[str] = []

        def reach(a, b, kind):
            if b not in g.nodes or g.nodes[b]["kind"] == "external":    # only the codebase's own code: library objects end a path
                return
            links[(a, b, kind)] = None
            if b not in seen:
                seen.add(b); stack.append(b)

        for sid, how in run["starts"]:
            reach(rid, sid, "starts")
            if how == "script" and sid in main_of:
                reach(sid, main_of[sid], "runs")
        if run["tests"] is not None:
            for p in run["tests"]:
                base = (Path(g.root) / p).resolve()
                for f, mid in g.modules_by_file.items():
                    if _is_test_file(f) and (Path(f) == base or base in Path(f).parents):
                        reach(rid, mid, "collects")
        while stack:
            cur = stack.pop()
            n = g.nodes[cur]
            reached_by[cur].add(i)
            for t, kind in out.get(cur, []):
                reach(cur, t, kind)
            if n["kind"] == "module":
                parts = cur.split(".")
                for k in range(1, len(parts)):                       # loading a.b.c first runs a/__init__ and a/b/__init__
                    if ".".join(parts[:k]) in modules:
                        reach(cur, ".".join(parts[:k]), "package")
                if run["kind"] != "function":
                    for f in registers.get(cur, []):
                        reach(cur, f, "registers")
                if run["tests"] is not None and _is_test_file(n["file"]):
                    for f in contains.get(cur, []) + [m for c in contains.get(cur, []) if g.nodes[c]["kind"] == "class"
                                                      and c.split(".")[-1].startswith("Test") for m in contains.get(c, [])]:
                        if g.nodes[f]["kind"] in ("function", "method") and g.nodes[f]["name"].startswith("test"):
                            reach(cur, f, "collects")
            elif n["kind"] == "class":
                for m in contains.get(cur, []):
                    if g.nodes[m]["kind"] == "method" and (re.fullmatch(r"__\w+__", g.nodes[m]["name"]) or m in lib_hooks):
                        reach(cur, m, "implicit" if m not in lib_hooks else "library calls")
            elif n["kind"] == "method":
                for b in base_of.get(cur, []):
                    reach(cur, b, "implements")

    fns = [n for n in g.nodes.values() if n["kind"] in ("function", "method")]
    per_file: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for n in g.nodes.values():
        if n["kind"] in ("function", "method", "class", "module", "main"):
            n["reached"] = n["id"] in reached_by
            if n["reached"]:
                n["runs"] = sorted(reached_by[n["id"]])
    for n in fns:
        per_file[n["file"]][1] += 1
        per_file[n["file"]][0] += n["reached"]
    hit = sum(n["reached"] for n in fns)
    for i, run in enumerate(runs):
        run["reached"] = sum(1 for n in fns if i in reached_by.get(n["id"], ()))
        run["starts"] = [s for s, _ in run["starts"]]
    return {
        "links": [list(k) for k in links],
        "coverage": {"functions": len(fns), "reached": hit, "percent": round(100 * hit / len(fns), 1) if fns else 100.0,
                     "files": {f: {"reached": a, "functions": b} for f, (a, b) in sorted(per_file.items())}},
    }


# ------------------------------------------------------------------ entry points
def entries(g, root: Path, given: list[str]) -> dict:
    """Where the codebase starts, from the code alone.
    An entry file is a file no other (non-test) project file imports, or a file with an if __name__ == "__main__" block.
    For each: what starts first (its __main__ block's calls, its top-level calls, the functions a library decorator registers
    in the code it loads), the commands the project declares for it, and how many functions it reaches.
    Test files are one entry: the test suite. Returns {entries, unreached, idle}."""
    parent = {t: s_ for (s_, t, k) in g.edges if k == "contains"}

    def module_of(nid):
        while nid in parent and g.nodes.get(nid, {}).get("kind") != "module":
            nid = parent[nid]
        return nid if g.nodes.get(nid, {}).get("kind") == "module" else None

    mods = {n["id"]: n for n in g.nodes.values() if n["kind"] == "module"}
    imported = set()
    for (src, tgt, kind) in g.edges:
        if kind != "imports" or tgt not in g.nodes:
            continue
        a, b = module_of(src), module_of(tgt)
        if a and b and a != b and not _is_test_file(mods[a]["file"]):
            imported.add(b)
    main_of = {n["module"]: n["id"] for n in g.nodes.values() if n["kind"] == "main"}
    fns = [n for n in g.nodes.values() if n["kind"] in ("function", "method")]
    is_fn = lambda i: g.nodes.get(i, {}).get("kind") in ("function", "method")

    declared: dict[str, list[str]] = defaultdict(list)                  # module -> commands the project declares for it
    for cmd in dict.fromkeys(list(given) + detect_commands(g, root)):
        run = parse_command(g, root, cmd)
        for sid, _ in run["starts"]:
            m = sid if sid in mods else module_of(sid)
            if m and cmd not in declared[m]:
                declared[m].append(cmd)

    out, reached_any, idle = [], set(), []
    for mid, m in sorted(mods.items(), key=lambda kv: kv[1]["file"]):
        if _is_test_file(m["file"]):
            continue
        has_main = mid in main_of
        if not has_main and (mid in imported or m["file"].endswith("__init__.py")):
            continue
        run = {"command": "", "kind": "script" if has_main else "module", "starts": [(mid, "script" if has_main else "module")],
               "tests": None}
        links = follow(g, [run])["links"]
        reached = {n["id"] for n in fns if n.get("reached")}
        first = []
        for a, b, k in links:
            if not is_fn(b) and g.nodes.get(b, {}).get("kind") != "class":
                continue
            b = b + ".__init__" if g.nodes[b]["kind"] == "class" and b + ".__init__" in g.nodes else b
            if not is_fn(b):
                continue
            if has_main and a == main_of[mid] and k in ("calls", "instantiates"):
                first.append({"id": b, "how": "__main__", "text": ""})
            elif a == mid and k in ("calls", "instantiates"):
                first.append({"id": b, "how": "top-level", "text": ""})
            elif k == "registers" and not _is_test_file(g.nodes[b]["file"]):
                site = (g.edges.get((module_of(b), b, "registers")) or {}).get("sites") or [{}]
                first.append({"id": b, "how": "registered", "text": site[0].get("text", "")})
        first = list({f["id"]: f for f in reversed(first)}.values())[::-1]
        if not first:
            idle.append(mid)
            continue
        reached_any |= reached
        out.append({"id": mid, "file": m["file"], "kind": "script" if has_main else "loaded", "commands": declared.get(mid, []),
                    "first": first, "reached": len(reached), "files": len({g.nodes[i]["file"] for i in reached})})
    tests = [mid for mid, m in mods.items() if _is_test_file(m["file"])]
    if tests:
        run = parse_command(g, root, "pytest")
        links = follow(g, [run])["links"]
        reached = {n["id"] for n in fns if n.get("reached")}
        reached_any |= reached
        collected = [b for a, b, k in links if k == "collects" and is_fn(b)]
        out.append({"id": "tests", "file": "", "kind": "tests", "commands": [],
                    "first": [{"id": b, "how": "test", "text": ""} for b in collected],
                    "reached": len(reached), "files": len({g.nodes[b]["file"] for b in collected})})
    for n in g.nodes.values():
        n.pop("runs", None)
    return {"entries": out, "unreached": sorted(n["id"] for n in fns if n["id"] not in reached_any), "idle": idle}
