"""Builds a graph of a Python codebase without running it.

Objects: every module, class, function, method, and module / class / instance variable written in the code,
plus the library objects the code reaches (external).
Relations between them: contains, imports, inherits, decorated_by, calls, instantiates, instance_of,
assigned_from, uses.

Extraction is done with Python's `ast`. Every name the code refers to is resolved with Jedi
(https://github.com/davidhalter/jedi), which follows imports, assignments, `self.` attributes and return types
across the whole repository and into the installed libraries.
"""

from __future__ import annotations

import ast
import re
import sys
import time
from collections import defaultdict

from .metrics import hotspots
from .commands import detect_commands, entries, follow, parse_command
from pathlib import Path
from typing import Any

import jedi

# directories that never hold the project's own source
_SKIP_NAMES = {"node_modules", "__pycache__", "site-packages", "dist-packages"}

MAX_SITES = 25          # call sites kept per relation
MAX_TEXT = 160          # characters kept from a source expression


def _skip_dir(d: Path) -> bool:
    return d.name.startswith(".") or d.name in _SKIP_NAMES or (d / "pyvenv.cfg").exists()


def find_python_files(root: Path) -> list[Path]:
    out: list[Path] = []
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            entries = sorted(d.iterdir())
        except OSError:
            continue
        for e in entries:
            if e.is_dir():
                if not _skip_dir(e):
                    stack.append(e)
            elif e.suffix == ".py":
                out.append(e)
    return sorted(out)


_BRANCH = (ast.If, ast.IfExp, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.With, ast.AsyncWith, ast.Assert,
           ast.comprehension, ast.match_case)


def _complexity(fn: ast.AST) -> int:
    """Cyclomatic complexity (McCabe): 1 + each branch point in the function's own body, nested defs excluded."""
    n, stack = 1, list(ast.iter_child_nodes(fn))
    while stack:
        x = stack.pop()
        if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(x, _BRANCH):
            n += 1 + (len(x.ifs) if isinstance(x, ast.comprehension) else 0)
        elif isinstance(x, ast.BoolOp):
            n += len(x.values) - 1
        stack.extend(ast.iter_child_nodes(x))
    return n


_BLOCK = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith,
          ast.Match) + ((ast.TryStar,) if hasattr(ast, "TryStar") else ())


def _nesting(fn: ast.AST) -> int:
    """Deepest nesting of blocks (if, loops, try, with, match) in the function's own body."""
    def depth(stmts, d):
        best = d
        for st in stmts:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            inner = d + 1 if isinstance(st, _BLOCK) else d
            for field in ("body", "orelse", "finalbody"):
                best = max(best, depth(getattr(st, field, []) or [], inner))
            for h in getattr(st, "handlers", []) or []:
                best = max(best, depth(h.body, inner))
            for c in getattr(st, "cases", []) or []:
                best = max(best, depth(c.body, inner))
        return best
    return depth(fn.body, 0)


def count_file_types(root: Path) -> dict[str, int]:
    """Every file under root, outside skipped directories, counted by extension (the name when there is none)."""
    out: dict[str, int] = defaultdict(int)
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            entries = list(d.iterdir())
        except OSError:
            continue
        for e in entries:
            if e.is_dir():
                if not _skip_dir(e):
                    stack.append(e)
            elif e.is_file():
                out[e.name if e.name.startswith(".") or not e.suffix else e.suffix.lower()] += 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))


def module_name(root: Path, path: Path) -> str:
    parts = list(path.relative_to(root).with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) or path.stem


def _text(node: ast.AST | None) -> str | None:
    if node is None:
        return None
    try:
        t = ast.unparse(node)
    except Exception:
        return None
    return t if len(t) <= MAX_TEXT else t[: MAX_TEXT - 1] + "…"


def _args(call: ast.Call) -> list[list[str]]:
    """The arguments as written: [[name or position, source text], ...]."""
    out = [[str(i), _text(a) or ""] for i, a in enumerate(call.args)]
    out += [[k.arg or "**", _text(k.value) or ""] for k in call.keywords]
    return out


def _doc(node: ast.AST) -> str | None:
    try:
        return ast.get_docstring(node)  # type: ignore[arg-type]
    except Exception:
        return None


def _name_pos(expr: ast.AST) -> tuple[int, int] | None:
    """Line / column of the name Jedi should resolve for an expression (the last identifier written)."""
    if isinstance(expr, ast.Name):
        return expr.lineno, expr.col_offset
    if isinstance(expr, ast.Attribute) and expr.end_lineno is not None and expr.end_col_offset is not None:
        return expr.end_lineno, expr.end_col_offset - len(expr.attr)
    if isinstance(expr, ast.Call):
        return _name_pos(expr.func)
    if isinstance(expr, ast.Subscript):
        return _name_pos(expr.value)
    return None


class Graph:
    def __init__(self, root: Path):
        self.root = root
        self.nodes: dict[str, dict] = {}
        self.edges: dict[tuple[str, str, str], dict] = {}
        self.unresolved: list[dict] = []
        self.through: list[tuple] = []                        # (caller, function, site): a method called on a decorated function
        self.by_def: dict[tuple[str, int, str], str] = {}     # (abs file, line, name) -> node id
        self.modules_by_file: dict[str, str] = {}

    def add_node(self, nid: str, **data: Any) -> str:
        if nid not in self.nodes:
            self.nodes[nid] = {"id": nid, **{k: v for k, v in data.items() if v is not None}}
        return nid

    def add_edge(self, source: str, target: str, kind: str, site: dict | None = None) -> None:
        if source == target and kind != "calls":
            return
        e = self.edges.setdefault((source, target, kind),
                                  {"source": source, "target": target, "kind": kind, "count": 0, "sites": []})
        e["count"] += 1
        if site and len(e["sites"]) < MAX_SITES:
            e["sites"].append(site)

    def rel(self, path: Path) -> str:
        return str(path.relative_to(self.root))


class _Extractor(ast.NodeVisitor):
    """One module: declares its objects and queues every reference for Jedi."""

    def __init__(self, g: Graph, path: Path, mod: str, refs: list):
        self.g, self.path, self.mod, self.refs = g, path, mod, refs
        self.file = g.rel(path)
        self.scope: list[str] = [mod]          # node ids, innermost last
        self.scope_kind: list[str] = ["module"]
        self.locals: list[set[str]] = [set()]  # names bound in each function scope
        self.self_name: list[str | None] = [None]
        self.class_of: list[str | None] = [None]

    # -- helpers
    def _def(self, nid: str, line: int, name: str, **data: Any) -> str:
        if nid in self.g.nodes:
            nid = f"{nid}@{line}"
        self.g.add_node(nid, name=name, file=self.file, line=line, **data)
        self.g.by_def[(str(self.path), line, name)] = nid
        self.g.add_edge(self.scope[-1], nid, "contains")
        return nid

    def _ref(self, kind: str, expr: ast.AST, site_node: ast.AST, extra: dict | None = None, source: str | None = None) -> None:
        pos = _name_pos(expr)
        if pos is None:
            return
        self.refs.append({
            "kind": kind, "source": source or self.scope[-1], "pos": pos, "text": _text(expr),
            "site": {"file": self.file, "line": getattr(site_node, "lineno", pos[0]), **(extra or {})},
        })

    def _decorators(self, node: ast.AST, nid: str) -> None:
        for d in getattr(node, "decorator_list", []):
            self._ref("decorated_by", d, d, {"text": _text(d)}, source=nid)

    # -- definitions
    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        nid = self._def(f"{self.scope[-1]}.{node.name}", node.lineno, node.name, kind="class", end_line=node.end_lineno,
                        doc=_doc(node),
                  bases=[_text(b) for b in node.bases] or None)
        self._decorators(node, nid)
        for b in node.bases:
            self._ref("inherits", b, b, source=nid)
        self.scope.append(nid); self.scope_kind.append("class"); self.class_of.append(nid)
        self.locals.append(set()); self.self_name.append(None)
        for stmt in node.body:
            self.visit(stmt)
        self.scope.pop(); self.scope_kind.pop(); self.class_of.pop(); self.locals.pop(); self.self_name.pop()

    def _function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        in_class = self.scope_kind[-1] == "class"
        nid = self._def(f"{self.scope[-1]}.{node.name}", node.lineno, node.name, kind="method" if in_class else "function",
                        end_line=node.end_lineno,
                  doc=_doc(node), signature=f"({_text(node.args) or ''})" + (f" -> {_text(node.returns)}" if node.returns
                          else ""),
                  is_async=isinstance(node, ast.AsyncFunctionDef) or None, complexity=_complexity(node), nesting=_nesting(node),
                  params=len([a for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs if a.arg not in ("self", "cls")])
                  + bool(node.args.vararg) + bool(node.args.kwarg))
        self._decorators(node, nid)
        params = [a.arg for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs]
        params += [a.arg for a in (node.args.vararg, node.args.kwarg) if a]
        bound = set(params)
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, (ast.Store, ast.Del)):
                bound.add(sub.id)
            elif isinstance(sub, (ast.Import, ast.ImportFrom)):
                bound.update((a.asname or a.name).split(".")[0] for a in sub.names)
            elif isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and sub is not node:
                bound.add(sub.name)
            elif isinstance(sub, (ast.Global, ast.Nonlocal)):
                bound.difference_update(sub.names)
        self_name = params[0] if in_class and params and not any(
            isinstance(d, ast.Name) and d.id == "staticmethod" for d in node.decorator_list) else None
        self.scope.append(nid); self.scope_kind.append("function"); self.class_of.append(self.class_of[-1] if in_class else None)
        self.locals.append(bound); self.self_name.append(self_name)
        for stmt in node.body:
            self.visit(stmt)
        self.scope.pop(); self.scope_kind.pop(); self.class_of.pop(); self.locals.pop(); self.self_name.pop()

    visit_FunctionDef = _function
    visit_AsyncFunctionDef = _function

    # -- variables
    def _assign(self, targets: list[ast.AST], value: ast.AST | None, node: ast.AST, annotation: ast.AST | None = None) -> None:
        kind = self.scope_kind[-1]
        for t in targets:
            nid = None
            if isinstance(t, ast.Name) and kind in ("module", "class"):
                nid = f"{self.scope[-1]}.{t.id}"
                if nid not in self.g.nodes:
                    self._def(nid, t.lineno, t.id, kind="variable" if kind == "module" else "attribute",
                              value=_text(value), annotation=_text(annotation))
            elif (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and kind == "function"
                  and self.self_name[-1] and t.value.id == self.self_name[-1] and self.class_of[-1]):
                cls = self.class_of[-1]
                nid = f"{cls}.{t.attr}"
                if nid not in self.g.nodes:
                    self.g.add_node(nid, kind="attribute", name=t.attr, file=self.file, line=t.lineno,
                                    value=_text(value), annotation=_text(annotation))
                    self.g.by_def[(str(self.path), t.lineno, t.attr)] = nid
                    self.g.add_edge(cls, nid, "contains")
            elif isinstance(t, (ast.Tuple, ast.List)):
                self._assign(list(t.elts), None, node)
                continue
            if nid and isinstance(value, ast.Call):
                self._ref("value_of", value.func, value, {"args": _args(value)}, source=nid)

    def visit_Assign(self, node: ast.Assign) -> None:
        self._assign(node.targets, node.value, node)
        self.generic_visit(node)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self._assign([node.target], node.value, node, node.annotation)
        self.generic_visit(node)

    # -- imports
    def visit_Import(self, node: ast.Import) -> None:
        for a in node.names:
            self.refs.append({"kind": "import", "source": self.scope[-1], "module": a.name, "names": None,
                              "site": {"file": self.file, "line": node.lineno}})

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        base = node.module or ""
        if node.level:
            pkg = self.mod.split(".")
            if not self.path.name == "__init__.py":
                pkg = pkg[:-1]
            pkg = pkg[: len(pkg) - (node.level - 1)] if node.level > 1 else pkg
            base = ".".join([*pkg, base] if base else pkg)
        self.refs.append({"kind": "import", "source": self.scope[-1], "module": base, "names": [a.name for a in node.names],
                          "site": {"file": self.file, "line": node.lineno}})

    # -- references
    def visit_Call(self, node: ast.Call) -> None:
        self._ref("call", node.func, node, {"text": _text(node.func), "args": _args(node)})
        # transcode.delay(x): a method of what a library's decorator made from a project function
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, (ast.Name, ast.Attribute)):
            self._ref("through", node.func.value, node, {"text": _text(node.func)})
        # a name passed as an argument may be a function handed over to be called later (callback, registration)
        for i, a in enumerate([*node.args, *[k.value for k in node.keywords]]):
            if isinstance(a, (ast.Name, ast.Attribute)):
                arg = str(i) if i < len(node.args) else node.keywords[i - len(node.args)].arg
                self._ref("passed", a, node, {"text": _text(node.func), "arg": arg})
        self.generic_visit(node)

    def visit_Return(self, node: ast.Return) -> None:
        if isinstance(node.value, (ast.Name, ast.Attribute)):
            self._ref("returned", node.value, node, {"text": _text(node.value)})
        self.generic_visit(node)

    def visit_If(self, node: ast.If) -> None:
        # if __name__ == "__main__": the module is run as a script
        t = node.test
        if (self.scope_kind[-1] == "module" and isinstance(t, ast.Compare) and isinstance(t.left, ast.Name)
            and t.left.id == "__name__"
                and len(t.comparators) == 1 and isinstance(t.comparators[0], ast.Constant)
                and t.comparators[0].value == "__main__"):
            # its body only runs when the file is run as a script: its own node, so importing the module does not run it
            self.g.nodes[self.mod]["main_block"] = node.lineno
            mid = f"{self.mod}:__main__"
            self.g.add_node(mid, kind="main", name="__main__", module=self.mod, file=self.file, line=node.lineno,
                            end_line=node.end_lineno)
            self.g.add_edge(self.mod, mid, "contains")
            self.scope.append(mid); self.scope_kind.append("module"); self.class_of.append(None)
            self.locals.append(set()); self.self_name.append(None)
            for stmt in node.body:
                self.visit(stmt)
            self.scope.pop(); self.scope_kind.pop(); self.class_of.pop(); self.locals.pop(); self.self_name.pop()
            for stmt in node.orelse:
                self.visit(stmt)
            return
        self.generic_visit(node)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load) and self.scope_kind[-1] == "function" and node.id not in self.locals[-1]:
            key = (self.scope[-1], node.id)
            if key not in self.g._seen_use:
                self.g._seen_use.add(key)
                self._ref("use", node, node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        # self.<attr> read inside a method: the attribute object it refers to
        if (isinstance(node.ctx, ast.Load) and isinstance(node.value, ast.Name) and self.scope_kind[-1] == "function"
                and self.self_name[-1] and node.value.id == self.self_name[-1]):
            key = (self.scope[-1], "self." + node.attr)
            if key not in self.g._seen_use:
                self.g._seen_use.add(key)
                self._ref("use", node, node)
        self.generic_visit(node)


def _environment(root: Path, python: str | None):
    """The Python environment the analysed code runs with, so Jedi can follow imports into its libraries."""
    cands = [python] if python else [str(root / d / "bin" / "python") for d in (".venv", "venv", "env")]
    for c in cands:
        if c and Path(c).exists():
            try:
                return jedi.create_environment(c, safe=False), c
            except Exception:
                pass
    return jedi.get_default_environment(), sys.executable


def analyse(root: str | Path, python: str | None = None, progress: bool = True, run: list[str] | None = None) -> dict:
    t0 = time.time()
    root = Path(root).resolve()
    g = Graph(root)
    g._seen_use = set()  # type: ignore[attr-defined]
    env, env_python = _environment(root, python)
    project = jedi.Project(str(root), environment_path=env_python if Path(env_python).exists() else None)
    files = find_python_files(root)
    errors: list[dict] = []
    refs_by_file: dict[Path, list] = {}
    declared: list[tuple[str, int, str]] = []

    # 1. objects, from the source
    for path in files:
        mod = module_name(root, path)
        try:
            src = path.read_text(encoding="utf-8-sig", errors="replace")
            tree = ast.parse(src, filename=str(path))
        except SyntaxError as e:
            errors.append({"file": g.rel(path), "error": f"SyntaxError: {e.msg} (line {e.lineno})"})
            continue
        g.add_node(mod, kind="module", name=mod.split(".")[-1], file=g.rel(path), line=1,
                   end_line=len(src.splitlines()), doc=_doc(tree))
        g.modules_by_file[str(path)] = mod
        refs: list = []
        _Extractor(g, path, mod, refs).visit(tree)
        for d in ast.walk(tree):
            if isinstance(d, (ast.FunctionDef, ast.AsyncFunctionDef)):
                declared.append((str(path), d.lineno, d.name))
        refs_by_file[path] = refs
    project_modules = {n["id"] for n in g.nodes.values() if n["kind"] == "module"}
    for path in files:  # __main__.py is run as a script too
        if path.name == "__main__.py" and str(path) in g.modules_by_file:
            g.nodes[g.modules_by_file[str(path)]]["main_block"] = 1

    # 2. relations, resolved with Jedi
    total = sum(len(r) for r in refs_by_file.values())
    done = 0
    stats = defaultdict(int)
    for path, refs in refs_by_file.items():
        script = None
        for r in refs:
            done += 1
            if progress and done % 500 == 0:
                print(f"[openhood] resolving {done}/{total}", file=sys.stderr)
            if r["kind"] == "import":
                _import(g, r, project_modules)
                continue
            if script is None:
                try:
                    script = jedi.Script(path=str(path), project=project, environment=env)
                except Exception as e:
                    errors.append({"file": g.rel(path), "error": f"jedi: {e}"})
                    break
            target = _resolve(g, script, r["pos"], stats)
            _relate(g, r, target, stats)

    _overrides(g)
    _library_overrides(g, project, env)
    _indirect(g)
    _through_library(g)
    missing = [{"file": g.rel(Path(f)), "line": l, "name": n} for f, l, n in declared if (f, l, n) not in g.by_def]
    starts = entries(g, root, list(run or []))
    commands = list(run) if run else detect_commands(g, root)
    runs = [{**parse_command(g, root, c), "declared": not run} for c in commands]
    flow = follow(g, runs)
    hot = hotspots(g, root)

    _boxes(g)
    nodes = list(g.nodes.values())
    edges = [e for e in g.edges.values() if e["target"] in g.nodes and e["source"] in g.nodes]
    kinds_n: dict[str, int] = defaultdict(int)
    for n in nodes:
        kinds_n[n["kind"]] += 1
    kinds_e: dict[str, int] = defaultdict(int)
    for e in edges:
        kinds_e[e["kind"]] += 1
    return {
        "tool": "openhood",
        "root": str(root),
        "name": root.name,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "duration_ms": int((time.time() - t0) * 1000),
        "python": env_python,
        "resolver": f"jedi {jedi.__version__}",
        "stats": {"files": len(files), "file_types": count_file_types(root), "nodes": dict(kinds_n), "edges": dict(kinds_e),
                  "unresolved": len(g.unresolved), "builtin_refs": stats["builtin"],
                  "functions": {"declared": len(declared), "extracted": len(declared) - len(missing), "missing": missing},
                  "coverage": flow["coverage"]},
        "runs": runs,
        "entries": starts["entries"], "unreached": starts["unreached"], "idle": starts["idle"],
        "call_graph": {"links": flow["links"]},
        "hotspots": hot,
        "nodes": nodes,
        "edges": edges,
        "unresolved": g.unresolved,
        "errors": errors,
    }


def _import(g: Graph, r: dict, project_modules: set[str]) -> None:
    base = r["module"]
    targets = []
    if r["names"]:
        for n in r["names"]:
            full = f"{base}.{n}" if base else n
            targets.append(full if full in project_modules else base)
    else:
        targets.append(base)
    for t in dict.fromkeys(targets):
        if not t:
            continue
        if t in project_modules:
            nid = t
        else:
            # longest project module prefix, else the library module
            parts = t.split(".")
            nid = next((".".join(parts[:i]) for i in range(len(parts), 0, -1) if ".".join(parts[:i]) in project_modules), None)
            if nid is None:
                nid = _external(g, t, "module")
        g.add_edge(r["source"], nid, "imports", {**r["site"], "names": r["names"]})


def _external(g: Graph, full_name: str, typ: str | None) -> str:
    nid = f"ext:{full_name}"
    if nid not in g.nodes:
        pkg = full_name.split(".")[0]
        g.add_node(nid, kind="external", name=full_name.split(".")[-1], full_name=full_name, package=pkg, type=typ,
                   stdlib=(pkg in sys.stdlib_module_names) or None)
    return nid


def _resolve(g: Graph, script: jedi.Script, pos: tuple[int, int], stats: dict) -> tuple[str, str] | None:
    """(node id, jedi type) of what the name at pos refers to, or None."""
    try:
        defs = script.goto(pos[0], pos[1], follow_imports=True)
    except Exception:
        return None
    if not defs:
        try:
            defs = script.infer(pos[0], pos[1])
        except Exception:
            return None
    if not defs:
        return None
    d = defs[0]
    if d.in_builtin_module():
        stats["builtin"] += 1
        return ("builtin", d.type)
    mp = str(d.module_path) if d.module_path else None
    if mp and mp.startswith(str(g.root) + "/") and mp in g.modules_by_file:
        if d.type == "module":
            return (g.modules_by_file[mp], "module")
        nid = g.by_def.get((mp, d.line, d.name))
        if nid:
            return (nid, d.type)
        return ("local", d.type)          # a parameter / local variable of the project
    full = d.full_name or (f"{d.module_name}.{d.name}" if d.module_name else d.name)
    if not full:
        return None
    return (_external(g, full, d.type), d.type)


def _relate(g: Graph, r: dict, target: tuple[str, str] | None, stats: dict) -> None:
    kind = r["kind"]
    if target is None:
        if kind in ("call", "value_of", "inherits", "decorated_by"):
            g.unresolved.append({"source": r["source"], "kind": kind, "text": r["text"], **r["site"]})
        return
    tid, typ = target
    # step(): a parameter or a local variable, the code alone does not say which function
    if tid == "local" and kind == "call":
        g.unresolved.append({"source": r["source"], "kind": kind, "text": r["text"], **r["site"]})
    if tid in ("builtin", "local"):
        return
    site = r["site"]
    if kind == "call":
        g.add_edge(r["source"], tid, "instantiates" if typ == "class" else "calls", site)
    elif kind == "value_of":
        g.add_edge(r["source"], tid, "instance_of" if typ == "class" else "assigned_from", site)
    elif kind == "use":
        if (g.nodes.get(tid, {}).get("kind") in ("variable", "attribute", "external")
            and typ not in ("function", "class", "module")):
            g.add_edge(r["source"], tid, "uses", site)
    elif kind in ("inherits", "decorated_by"):
        g.add_edge(r["source"], tid, kind, site)
    elif kind == "through":
        if g.nodes.get(tid, {}).get("kind") in ("function", "method"):
            g.through.append((r["source"], tid, site))
    elif kind in ("passed", "returned"):
        if g.nodes.get(tid, {}).get("kind") in ("function", "method", "class"):
            g.add_edge(r["source"], tid, "passes" if kind == "passed" else "returns", site)


# ------------------------------------------------------------------ overrides and reachability


def _overrides(g: Graph) -> None:
    """Base.m -> Sub.m for every method a subclass redefines: a call to Base.m may run Sub.m."""
    subs: dict[str, list[str]] = defaultdict(list)
    for (src, tgt, kind) in g.edges:
        if kind == "inherits":
            subs[tgt].append(src)
    methods: dict[str, dict[str, str]] = defaultdict(dict)
    for (src, tgt, kind) in g.edges:
        if kind == "contains" and g.nodes.get(tgt, {}).get("kind") == "method":
            methods[src].setdefault(g.nodes[tgt]["name"], tgt)
    for base, ms in list(methods.items()):
        seen, stack = set(), list(subs.get(base, []))
        while stack:
            sub = stack.pop()
            if sub in seen:
                continue
            seen.add(sub)
            for name, mid in ms.items():
                if name in methods.get(sub, {}):
                    g.add_edge(mid, methods[sub][name], "overridden_by")
            stack.extend(subs.get(sub, []))


def _indirect(g: Graph) -> None:
    """Calls the project's code does not make itself, read from the code:
    registers  module -> function: a library decorator receives the function when the module loads; the library calls it later.
    implicit   class -> method: a special method (__x__) Python calls, or a member of a library base class the library calls."""
    parent = {t: s for (s, t, k) in g.edges if k == "contains"}

    def module_of(nid):
        while nid in parent and g.nodes.get(nid, {}).get("kind") != "module":
            nid = parent[nid]
        return nid

    decorated = []
    for (src, tgt, kind), e in list(g.edges.items()):
        if kind == "decorated_by" and tgt.startswith("ext:") and not g.nodes.get(tgt, {}).get("stdlib"):
            decorated.append((src, (e["sites"] or [{}])[0], g.nodes[tgt].get("full_name", tgt[4:])))
    for u in g.unresolved:
        if u["kind"] == "decorated_by":
            decorated.append((u["source"], {"line": u.get("line")}, u.get("text", "")))
    for f, site, text in decorated:
        if g.nodes.get(f, {}).get("kind") in ("function", "method", "class"):
            g.add_edge(module_of(f), f, "registers", {"line": site.get("line") or g.nodes[f].get("line"), "text": f"@{text}"})
    from .commands import _is_test_file
    for m in [n for n in g.nodes.values() if n["kind"] == "module" and _is_test_file(n["file"])]:
        for f in [c for (s_, c, k) in list(g.edges) if s_ == m["id"] and k == "contains"]:
            fn = g.nodes[f]
            targets = ([f] if fn["kind"] == "function" else [c for (s_, c, k) in list(g.edges) if s_ == f and k == "contains"]
                       if fn["kind"] == "class" and fn["name"].startswith("Test") else [])
            for t in targets:
                if g.nodes[t]["kind"] in ("function", "method") and g.nodes[t]["name"].startswith("test"):
                    g.add_edge(m["id"], t, "registers", {"line": g.nodes[t].get("line"), "text": "collected by the test runner"})
    for (src, tgt, kind), e in list(g.edges.items()):
        if kind == "overridden_by" and src.startswith("ext:") and tgt in parent:
            g.add_edge(parent[tgt], tgt, "implicit",
                       {"line": g.nodes[tgt].get("line"), "text": f"overrides {g.nodes[src].get('full_name', src[4:])}"})
    for n in list(g.nodes.values()):
        if n["kind"] == "method" and re.fullmatch(r"__\w+__", n["name"]) and n["id"] in parent:
            g.add_edge(parent[n["id"]], n["id"], "implicit", {"line": n.get("line"), "text": "special method"})


def _boxes(g: Graph) -> None:
    """A function handed to a library call goes through that library: f -> box -> function, not f -> function.
    tasks.add_task(send_mail), pool.map(work, items). The standard library is not shown as a box."""
    called: dict[tuple, str] = {}
    for (src, tgt, kind), e in g.edges.items():
        if kind in ("calls", "instantiates") and tgt.startswith("ext:") and not g.nodes.get(tgt, {}).get("stdlib"):
            for x in e["sites"]:
                called[src, x.get("line"), x.get("text")] = tgt
    made_by: dict[str, str] = {}                                  # function -> the library of its decorator
    for (src, tgt, kind) in g.edges:
        if kind == "decorated_by" and tgt.startswith("ext:") and not g.nodes.get(tgt, {}).get("stdlib"):
            made_by[src] = g.nodes[tgt]["package"]
    for u in g.unresolved:
        if u["kind"] == "decorated_by" and "." in (u.get("text") or "") and not u["text"].startswith("functools."):
            made_by.setdefault(u["source"], u["text"].split(".")[0])
    for src, fn, x in g.through:
        if fn in made_by and g.nodes.get(src, {}).get("kind") in ("function", "method"):
            name = (x.get("text") or "").rpartition(".")[2]
            box = g.add_node(f"lib:{src}:{made_by[fn]}.{name}", kind="library", name=f"{name}()", file=g.nodes[src].get("file"),
                             line=x.get("line"), package=made_by[fn], full_name=f"{made_by[fn]}.{name}")
            g.add_edge(src, box, "into_library", {"line": x.get("line"), "text": x.get("text")})
            g.add_edge(box, fn, "library_runs", {"line": x.get("line"), "file": x.get("file"),
                                                 "text": f"decorated by {made_by[fn]}"})
    for (src, tgt, kind), e in list(g.edges.items()):
        if kind != "passes" or g.nodes.get(src, {}).get("kind") not in ("function", "method"):
            continue
        left = []
        for x in e["sites"]:
            lib = called.get((src, x.get("line"), x.get("text")))
            if not lib:
                left.append(x)
                continue
            n = g.nodes[lib]
            box = g.add_node(f"lib:{src}:{n['full_name']}", kind="library", name=f"{n['name']}()", file=g.nodes[src].get("file"),
                             line=x.get("line"),
                             package=n["package"], full_name=n["full_name"])
            g.add_edge(src, box, "into_library", {"line": x.get("line"), "text": x.get("text")})
            g.add_edge(box, tgt, "library_runs", {"line": x.get("line"), "file": x.get("file"),
                                                  "text": f"handed to {x.get('text')}"})
        e["sites"], e["count"] = left, len(left)
        if not left:
            del g.edges[src, tgt, kind]


def runs_it(text: str) -> bool:
    """A library method that only reads or sets up its object runs nothing: graph.get_state, graph.add_node, agent.with_config."""
    return not re.match(r"a?(get|set|add|is|has|to|with|update|bind)_(?!or_)", text.rpartition(".")[2])


def _through_library(g: Graph) -> None:
    """Project functions a library object runs later, with the library shown as one black box. Three facts,
         all read from the code:
      1. a project function is handed to a library method on a project object     graph.add_node("x", classify_intent)
      2. another project object is made from that one (any number of steps)       compiled_graph = graph.compile()
      3. project code calls a library method on either object                      compiled_graph.astream(...)
    Adds a node lib:<object> (kind library) and edges caller -into_library-> box, box -library_runs-> function.
    The order the library runs them in is not known here."""
    parent = {t: s for (s, t, k) in g.edges if k == "contains"}
    uses: dict[str, list[str]] = defaultdict(list)
    for (s_, t, k) in g.edges:
        if k == "uses":
            uses[s_].append(t)
    VARS = ("variable", "attribute")

    def resolve(scope, name):                      # the project object `name` refers to, from inside `scope`
        for t in uses.get(scope, []):
            if g.nodes.get(t, {}).get("name") == name and g.nodes[t]["kind"] in VARS:
                return t
        cur = scope
        while cur:
            v = f"{cur}.{name}"
            if g.nodes.get(v, {}).get("kind") in VARS:
                return v
            cur = parent.get(cur)
        return None

    handed: dict[str, list] = defaultdict(list)     # object -> [(function, site)]
    for (src, tgt, kind), e in list(g.edges.items()):
        if kind != "passes" or g.nodes.get(tgt, {}).get("kind") not in ("function", "method"):
            continue
        for site in e["sites"]:
            m = re.fullmatch(r"(\w+)\.\w+", site.get("text") or "")
            obj = m and resolve(src, m.group(1))
            if obj:
                handed[obj].append((tgt, site, src))
    if not handed:
        return
    made_from = {}                                  # object -> the object it was made from
    for v in [n for n in g.nodes.values() if n["kind"] in VARS and n.get("value")]:
        m = re.match(r"(\w+)\s*\.", v["value"])
        base = m and resolve(parent.get(v["id"]), m.group(1))
        if base and base != v["id"]:
            made_from[v["id"]] = base

    def runs_of(obj):                              # [(function, hand-off site, scope that handed it)] along the chain
        out, seen = [], set()
        while obj and obj not in seen:
            seen.add(obj)
            out += handed.get(obj, [])
            obj = made_from.get(obj)
        return out

    done: set = set()
    for (src, tgt, kind), e in list(g.edges.items()):
        if (kind != "calls" or not tgt.startswith("ext:")
            or g.nodes.get(src, {}).get("kind") not in ("function", "method", "module", "main")):
            continue
        for site in e["sites"]:
            m = re.fullmatch(r"(\w+)\.\w+", site.get("text") or "")
            obj = m and resolve(src, m.group(1))
            fns = obj and runs_of(obj)
            # the code that hands the functions over is setting the object up, not running it
            if not fns or not runs_it(site.get("text") or "") or src in {h for _, _, h in fns}:
                continue
            o = g.nodes[obj]
            box = g.add_node(f"lib:{obj}", kind="library", name=o["name"], file=o.get("file"), line=o.get("line"),
                             package=g.nodes[tgt].get("full_name", tgt[4:]).split(".")[0], full_name=obj)
            g.add_edge(src, box, "into_library", {"line": site.get("line"), "text": site.get("text")})
            for f, hs, _ in fns:
                if (box, f, hs.get("line")) not in done:
                    done.add((box, f, hs.get("line")))
                    g.add_edge(box, f, "library_runs",
                               {"line": hs.get("line"), "file": hs.get("file"), "text": f"handed to {hs.get('text')}"})


def _library_overrides(g: Graph, project, env) -> None:
    """Methods that redefine a member of a library base class: the library calls them. Edge library base -> method."""
    members: dict[str, set[str]] = {}
    for (src, tgt, kind) in list(g.edges):
        if kind != "inherits" or not tgt.startswith("ext:"):
            continue
        full = g.nodes[tgt]["full_name"]
        if full not in members:
            mod, _, cls = full.rpartition(".")
            try:
                comps = jedi.Script(f"from {mod} import {cls}\n{cls}.", project=project, environment=env).complete(2,
                        len(cls) + 1)
                members[full] = {c.name for c in comps}
            except Exception:
                members[full] = set()
        for (s2, t2, k2) in list(g.edges):
            if (s2 == src and k2 == "contains" and g.nodes.get(t2, {}).get("kind") == "method"
                and g.nodes[t2]["name"] in members[full]):
                g.add_edge(tgt, t2, "overridden_by")
