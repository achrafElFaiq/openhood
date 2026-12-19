"""Scores the map against test_projects/*/expected.json: routes, handlers, and the functions behind each route.

python tests/score_projects.py [--python INTERPRETER] [--json OUT] [-v] [FOLDER ...]
A function counts as found when the API view would draw it: reachable from the route through the links the dashboard follows.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from openhood.analysis.graph import analyse                       # noqa: E402
from openhood.frameworks.fastapi import routes          # noqa: E402
from openhood.analysis.model import build                        # noqa: E402

PROJECTS = ROOT / "test_projects"
# what index.html draws (ITEM) and the links it follows (FLOW)
ITEM = {"module", "main", "class", "function", "method", "library"}
FLOW = {"calls", "instantiates", "passes", "returns", "overridden_by", "registers", "implicit", "into_library", "library_runs"}


def mapped(root: Path, python: str | None) -> dict:
    """{outcome, routes: {(method, path): (handler, functions behind it)}} as our tool sees the project."""
    model = build(root)
    api = routes(root, model)
    if not any(o["kind"] == "app" for o in api["routers"]):
        return {"outcome": "no_app", "routes": {}}
    if not api["routes"]:
        return {"outcome": "no_routes", "routes": {}}
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        graph = analyse(root, python=python)
    S, N = model["scopes"], {n["id"]: n for n in graph["nodes"]}

    def qual(sid: str) -> str:
        parts, s = [], S[sid]
        while s and s["kind"] != "Module":
            parts.append(s["name"])
            s = S.get(s["parent"])
        return f"{S[sid]['file']}:{'.'.join(reversed(parts))}"

    at = {(s["file"], s["line"], s["name"]): qual(sid) for sid, s in S.items() if s["kind"] in ("FunctionDef", "AsyncFunctionDef")}
    name = {i: at.get((n.get("file"), n.get("line"), n["name"])) for i, n in N.items()}
    by_pos = {(n["file"], n["line"], n["name"]): i for i, n in N.items() if n.get("file") and n.get("line")}

    def item(i: str | None) -> str | None:                                        # toItem: a class stands for its __init__
        if i not in N or N[i]["kind"] not in ITEM:
            return None
        return i + ".__init__" if N[i]["kind"] == "class" and i + ".__init__" in N else i

    def drawn(sid: str | None) -> str | None:                                     # gidOf: the graph node of a scope
        return by_pos.get((S[sid]["file"], S[sid]["line"], S[sid]["name"])) if sid in S else None

    out: dict[str, set[str]] = {}
    for e in graph["edges"]:
        if e["kind"] in FLOW and N[e["source"]]["kind"] in ITEM and (t := item(e["target"])):
            out.setdefault(e["source"], set()).add(t)
    for sid, subs in api["sub_dependencies"].items():                             # loadApi: a dependency -> those it declares
        if a := item(drawn(sid)):
            out.setdefault(a, set()).update(t for x in subs if (t := item(drawn(x))))
    res = {}
    for r in api["routes"]:
        if not r["served"]:
            continue
        h = qual(r["handler"]) if r["handler"] else None
        starts = [drawn(r["handler"]), *(item(drawn(x)) for d in r["depends_on"] for x in d["ids"])]      # loadApi: route -> these
        seen, todo = set(), [i for i in starts if i]
        while todo:
            i = todo.pop()
            if i not in seen:
                seen.add(i)
                todo.extend(out.get(i, ()))
        res[(r["method"], r["full_path"])] = (h, {name[i] for i in seen if name.get(i)} - {h})
    return {"outcome": "ok", "routes": res}


def pr(tp: int, fp: int, fn: int) -> str:
    p, r = tp / (tp + fp) if tp + fp else 1, tp / (tp + fn) if tp + fn else 1
    return f"right {p:4.0%}  found {r:4.0%}  ({tp} correct, {fp} wrong, {fn} missed)"


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("projects", nargs="*")
    a.add_argument("--python")
    a.add_argument("--json")
    a.add_argument("-v", action="store_true", help="list every difference")
    a = a.parse_args()
    T = {k: [0, 0, 0] for k in ("routes", "handlers", "dependencies", "runs")}
    wrong_total, outcomes, report = 0, [0, 0], {}
    for n in a.projects or sorted(p.parent.name for p in PROJECTS.glob("*/expected.json")):
        e = json.loads((PROJECTS / n / "expected.json").read_text())
        try:
            with ProcessPoolExecutor(1) as own:                                   # as a user runs it: results drift when one process analyses many
                m = own.submit(mapped, PROJECTS / n, a.python).result()
        except Exception as x:                                                    # noqa: BLE001  a crash is a result
            m = {"outcome": f"crash {type(x).__name__}: {x}", "routes": {}}
        outcomes[0] += m["outcome"] == e["outcome"]
        outcomes[1] += 1
        said, true = m["routes"], {(r["method"], r["path"]): r for r in e["routes"]}
        d = {"outcome": [m["outcome"], e["outcome"]], "routes_missed": sorted(map(" ".join, true.keys() - said.keys())),
             "routes_wrong": sorted(" ".join(str(x) for x in k) for k in said.keys() - true.keys()), "functions": {}}
        c = [len(said.keys() & true.keys()), len(said.keys() - true.keys()), len(true.keys() - said.keys())]
        T["routes"] = [x + y for x, y in zip(T["routes"], c)]
        f = [0, 0, 0]
        for k in said.keys() & true.keys():
            (h, got), t = said[k], true[k]
            T["handlers"][0 if h == t["handler"] else 1] += 1
            deps, runs = set(t["dependencies"]), set(t["runs"])
            for what, want in (("dependencies", deps), ("runs", runs)):
                T[what][0] += len(want & got)
                T[what][2] += len(want - got)
            extra = got - deps - runs - {t["handler"]}
            wrong_total += len(extra)
            f = [f[0] + len(got & (deps | runs)), f[1] + len(extra), f[2] + len((deps | runs) - got)]
            d["functions"][" ".join(k)] = {"missed_dependencies": sorted(deps - got), "missed_runs": sorted(runs - got), "wrong": sorted(extra),
                                           **({"handler": [h, t["handler"]]} if h != t["handler"] else {})}
        report[n] = d
        good = m["outcome"] == e["outcome"] and not any(c[1:]) and not any(f[1:])
        print(f"{'ok  ' if good else '    '} {n:34} routes {c[0]}/{c[0] + c[2]}{f' +{c[1]} wrong' if c[1] else ''}   functions {f[0]}/{f[0] + f[2]}"
              f"{f' +{f[1]} wrong' if f[1] else ''}" + ("" if m["outcome"] == e["outcome"] else f"   outcome {m['outcome']}, expected {e['outcome']}"))
        if a.v:
            for x in d["routes_missed"]:
                print(f"         route missed   {x}")
            for x in d["routes_wrong"]:
                print(f"         route wrong    {x}")
            for k in ("handler", "missed_dependencies", "missed_runs", "wrong"):
                for x in sorted({str(y) for v in d["functions"].values() for y in ([v[k]] if k == "handler" and k in v else v.get(k, []))}):
                    at = [route for route, v in d["functions"].items() if x in map(str, [v[k]] if k == "handler" and k in v else v.get(k, []))]
                    print(f"         {k:20} {x}   [{', '.join(sorted(at))}]")
    share = lambda n, of: f"{n}/{of} ({n / of if of else 1:.0%})"                  # noqa: E731
    print(f"\noutcome       {share(*outcomes)}")
    print(f"routes        {pr(*T['routes'])}")
    print(f"handlers      {share(T['handlers'][0], sum(T['handlers']))}")
    print(f"functions     {pr(T['dependencies'][0] + T['runs'][0], wrong_total, T['dependencies'][2] + T['runs'][2])}")
    for k in ("dependencies", "runs"):
        print(f"  {k:12}  found {share(T[k][0], T[k][0] + T[k][2])}")
    if a.json:
        Path(a.json).write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
