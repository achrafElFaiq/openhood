"""Hotspots: where the code is both important and hard to read.

Every number is read from the code or from the repository's git history:
  importance  fan-in (distinct callers), betweenness on the call graph, commits to the file
  difficulty  cyclomatic complexity, lines, nesting depth
Each factor is turned into a percentile among the ranked functions; the score is
importance x difficulty, 0-100. Test files and leaf helpers (one path, no project calls) are not ranked.
"""
from __future__ import annotations

import subprocess
import time
from collections import defaultdict, deque
from itertools import combinations
from pathlib import Path

from .commands import _is_test_file

FN_KINDS = ("function", "method")
CALL_KINDS = ("calls", "instantiates")
RECENT_DAYS = 90
MAX_COCHANGE_FILES = 30      # commits touching more files than this are bulk changes, left out of co-change


def _target_fn(g, tid: str) -> str | None:
    n = g.nodes.get(tid)
    if not n:
        return None
    if n["kind"] == "class":
        return tid + ".__init__" if tid + ".__init__" in g.nodes else None
    return tid if n["kind"] in FN_KINDS else None


def call_graph(g) -> dict[str, set[str]]:
    """Function -> distinct project functions it calls (creating a class counts as calling its __init__)."""
    out: dict[str, set[str]] = defaultdict(set)
    for e in g.edges.values():
        if e["kind"] not in CALL_KINDS or g.nodes.get(e["source"], {}).get("kind") not in FN_KINDS:
            continue
        t = _target_fn(g, e["target"])
        if t and t != e["source"]:
            out[e["source"]].add(t)
    return out


def betweenness(nodes: list[str], out: dict[str, set[str]]) -> dict[str, float]:
    """Brandes' algorithm on the directed, unweighted call graph."""
    bc = dict.fromkeys(nodes, 0.0)
    for s in nodes:
        stack, pred, sigma, dist = [], defaultdict(list), defaultdict(int), {}
        sigma[s], dist[s] = 1, 0
        q = deque([s])
        while q:
            v = q.popleft()
            stack.append(v)
            for w in out.get(v, ()):
                if w not in dist:
                    dist[w] = dist[v] + 1
                    q.append(w)
                if dist[w] == dist[v] + 1:
                    sigma[w] += sigma[v]
                    pred[w].append(v)
        delta = defaultdict(float)
        while stack:
            w = stack.pop()
            for v in pred[w]:
                delta[v] += sigma[v] / sigma[w] * (1 + delta[w])
            if w != s and w in bc:
                bc[w] += delta[w]
    return bc


def git_history(root: Path) -> dict | None:
    """Commits per file (all, and in the last RECENT_DAYS), authors per file, files changed together."""
    try:
        top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=10)
        if top.returncode:
            return None
        log = subprocess.run(["git", "-C", str(root), "log", "--no-merges", "--name-only", "--format=@@%at\t%an", "--", "."],
                             capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if log.returncode:
        return None
    base = Path(top.stdout.strip())
    prefix = str(root.relative_to(base)) if root != base else ""
    since = time.time() - RECENT_DAYS * 86400
    commits, recent, authors, pairs = defaultdict(int), defaultdict(int), defaultdict(set), defaultdict(int)
    total = 0
    for block in log.stdout.split("@@")[1:]:
        head, *paths = block.strip().split("\n")
        ts, _, author = head.partition("\t")
        files = []
        for p in paths:
            p = p.strip()
            if not p:
                continue
            if prefix:
                if not p.startswith(prefix + "/"):
                    continue
                p = p[len(prefix) + 1:]
            if (root / p).exists():
                files.append(p)
        total += 1
        for f in files:
            commits[f] += 1
            authors[f].add(author)
            if int(ts or 0) >= since:
                recent[f] += 1
        py = sorted(f for f in files if f.endswith(".py"))
        if 1 < len(py) <= MAX_COCHANGE_FILES:
            for a, b in combinations(py, 2):
                pairs[(a, b)] += 1
    cochange = [{"a": a, "b": b, "together": c, "a_commits": commits[a], "b_commits": commits[b]}
                for (a, b), c in pairs.items() if c >= 2]
    cochange.sort(key=lambda x: (-x["together"] / max(1, min(x["a_commits"], x["b_commits"])), -x["together"]))
    return {"commits": total, "recent_days": RECENT_DAYS,
            "files": {f: {"commits": commits[f], "recent": recent[f], "authors": len(authors[f])} for f in commits},
            "cochange": cochange[:20]}


def _percentiles(values: dict[str, float]) -> dict[str, float]:
    """Share of the other values strictly below each value (0 for the smallest, 1 for the largest)."""
    xs = sorted(values.values())
    n = len(xs)
    if n < 2:
        return dict.fromkeys(values, 0.0)
    import bisect
    return {k: bisect.bisect_left(xs, v) / (n - 1) for k, v in values.items()}


def hotspots(g, root: Path) -> dict:
    out = call_graph(g)
    fns = [n for n in g.nodes.values() if n["kind"] in FN_KINDS]
    test = {n["id"] for n in fns if _is_test_file(n.get("file", ""))}
    fan_in: dict[str, set[str]] = defaultdict(set)
    for a, bs in out.items():
        if a in test:
            continue
        for b in bs:
            fan_in[b].add(a)
    prod = [n["id"] for n in fns if n["id"] not in test]
    sub = {a: {b for b in bs if b not in test} for a, bs in out.items() if a not in test}
    bc = betweenness(prod, sub)
    unresolved_by_name: dict[str, int] = defaultdict(int)
    for u in g.unresolved:
        if u.get("kind") == "call" and u.get("text"):
            unresolved_by_name[u["text"].split(".")[-1].split("(")[0]] += 1
    git = git_history(root)

    rows = {}
    for n in fns:
        nid = n["id"]
        rows[nid] = {
            "id": nid, "file": n.get("file"),
            "fan_in": len(fan_in.get(nid, ())), "fan_out": len(out.get(nid, ())),
            "betweenness": round(bc.get(nid, 0.0), 2),
            "complexity": n.get("complexity", 1), "lines": (n.get("end_line") or n["line"]) - n["line"] + 1,
            "nesting": n.get("nesting", 0), "params": n.get("params", 0),
            "unresolved_same_name": unresolved_by_name.get(n["name"], 0),
            "test": nid in test,
        }
        if git:
            f = git["files"].get(n.get("file"), {})
            rows[nid]["file_commits"] = f.get("commits", 0)
            rows[nid]["file_recent"] = f.get("recent", 0)
            rows[nid]["file_authors"] = f.get("authors", 0)
        rows[nid]["leaf"] = rows[nid]["fan_out"] == 0 and rows[nid]["complexity"] == 1
        n["metrics"] = rows[nid]

    ranked = [r for r in rows.values() if not r["test"] and not r["leaf"]]
    pct = {k: _percentiles({r["id"]: r[k] for r in ranked}) for k in ("fan_in", "betweenness", "complexity", "lines", "nesting")}
    if git:
        pct["file_commits"] = _percentiles({r["id"]: r["file_commits"] for r in ranked})
    imp_keys = ["fan_in", "betweenness"] + (["file_commits"] if git else [])
    dif_keys = ["complexity", "lines", "nesting"]
    for r in ranked:
        imp = sum(pct[k][r["id"]] for k in imp_keys) / len(imp_keys)
        dif = sum(pct[k][r["id"]] for k in dif_keys) / len(dif_keys)
        r["importance"], r["difficulty"] = round(100 * imp), round(100 * dif)
        r["score"] = round(100 * imp * dif)
    ranked.sort(key=lambda r: -r["score"])
    return {
        "importance": imp_keys, "difficulty": dif_keys,
        "ranked": [r["id"] for r in ranked],
        "left_out": {"tests": len(test), "leaf_helpers": sum(1 for r in rows.values() if r["leaf"] and not r["test"])},
        "git": None if not git else {k: git[k] for k in ("commits", "recent_days", "cochange")},
    }
