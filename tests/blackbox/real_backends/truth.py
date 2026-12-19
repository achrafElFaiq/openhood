"""Reads what the independent recorder saw, and puts openhood's saved run in the same form."""
from collections import Counter, defaultdict
import os
from lib import read, HERE
PROJECT = ["compliance"]
class Truth:
    def __init__(self, path):
        self.calls, self.lines, self.unwind, self.handled, self.ret = {}, defaultdict(set), {}, defaultdict(list), {}
        for e in read(path):
            if e["t"] == "start": self.calls[e["id"]] = e
            elif e["id"] is None: continue
            elif e["t"] == "line": self.lines[e["id"]].add(e["line"])
            elif e["t"] == "unwind": self.unwind[e["id"]] = (e["exc"], e["e"])
            elif e["t"] == "handled": self.handled[e["id"]].append(e["exc"])
            else: self.ret[e["id"]] = e["type"]
    def of(self, rid): return [c for c in self.calls.values() if c["rid"] == rid]
    def names(self, rid): return Counter(f'{c["file"]}:{c["name"]}' for c in self.of(rid))
    def direct(self, rid): return Counter((self.calls[c["direct"]]["name"], c["name"]) for c in self.of(rid) if c["direct"])
    def raised(self, rid): return Counter((c["name"], self.unwind[c["id"]][0]) for c in self.of(rid) if c["id"] in self.unwind and self.unwind[c["id"]][0] not in ("GeneratorExit",))
    def lines_of(self, rid):
        out = defaultdict(set)
        for c in self.of(rid): out[f'{c["file"]}:{c["name"]}'] |= self.lines[c["id"]] - {c["line"]}
        return out
bare = lambda n: n.replace(".<locals>", "")
def o_names(s): return Counter(f'{c["file"]}:{bare(c["qualname"])}' for c in s["calls"])
def o_direct(s):
    by = {c["step"]: c for c in s["calls"]}
    return Counter((bare(by[c["parent_step"]]["qualname"]), bare(c["qualname"])) for c in s["calls"] if c["parent_step"] is not None and not c["via_package"])
def o_via(s):
    by = {c["step"]: c for c in s["calls"]}
    return Counter((bare(by[c["parent_step"]]["qualname"]) if c["parent_step"] is not None else None, c["via_package"], bare(c["qualname"])) for c in s["calls"] if c["via_package"] or c["parent_step"] is None)
def o_raised(s):
    er = {e["no"]: e for e in s["errors"]}
    return Counter((bare(c["qualname"]), er[c["error_no"]]["exception"].split(".")[-1]) for c in s["calls"] if c["error_no"])
def o_lines(s):
    out = defaultdict(set)
    for c in s["calls"]: out[f'{c["file"]}:{bare(c["qualname"])}'] |= set((c["detail"] or {}).get("lines", []))
    return out
def diff(a, b): return {"missing in openhood": dict(a - b), "only in openhood": dict(b - a)} if a != b else {}

def compare(check, label, T, rid, s, stub_got=None, host_port=None, strict_count=True, after=()):
    """the five comparisons made for every request"""
    check(f"{label}: functions called and how often", {}, diff(T.names(rid), o_names(s)))
    check(f"{label}: direct links caller -> callee", {}, dict(T.direct(rid) - o_direct(s)))
    made = Counter((T.calls[c["above"]]["name"], c["name"]) for c in T.of(rid) if c["above"])          # through the standard library
    roots = Counter(c["name"] for c in T.of(rid) if not c["above"]); src = {bare(c["qualname"]): open(os.path.join(HERE, "apps", PROJECT[0], c["file"])).read() for c in s["calls"]}      # started by asyncio or a thread pool: the caller must at least name it
    check(f"{label}: no link nobody made", {}, {k: v for k, v in (o_direct(s) - T.direct(rid)).items() if v > made[k] + roots[k[1]] or (not made[k] and k[1].split(".")[-1] not in src[k[0]])})
    check(f"{label}: every other call is under a caller through a library, or at the top", 0, sum(1 for c in s["calls"] if c["parent_step"] is not None and c["via_package"] and not c["via_name"]))
    check(f"{label}: functions left by an error", {}, diff(Counter({k: v for k, v in T.raised(rid).items() if k[0] not in after}), o_raised(s)))
    a, b = T.lines_of(rid), o_lines(s)
    check(f"{label}: lines that ran", {}, {k: {"not shown": sorted(a[k] - b[k]), "shown but did not run": sorted(b[k] - a[k])} for k in a if a[k] != b[k] and k.split(":")[1] not in after})
    if stub_got is not None: check(f"{label}: requests to the outside services", len(stub_got), sum(e["times"] for e in s["external"] if e["port"] == host_port), unspecified=not strict_count)
