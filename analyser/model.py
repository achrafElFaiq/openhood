"""The project model: every file's scopes and the names bound in them, joined into one graph through imports.

Built only from Python's own definitions:
- a scope is what Python's compiler treats as one (module, class, function, lambda, generator expression; list / set /
  dict comprehensions too on Python < 3.12, which inlines them);
- a binding is any place the grammar binds an identifier (assignment and loop targets, `with … as`, `except … as`,
  `:=`, parameters, `def` / `class` names, imports, `match` captures, type parameters, `del`);
- a use is a name read, resolved with Python's scope rules (local → enclosing functions → module → builtins).

Every statement stays attached to its scope, so no line is left out even when no rule reads it. Two checks come
with the output: the share of code lines inside a statement, and a comparison with Python's `symtable`.
"""

from __future__ import annotations

import ast
import builtins
import io
import json
import symtable
import sys
import tokenize
from pathlib import Path

from .core import find_python_files, module_name

MAX_TEXT = 120
_SCOPES = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.GeneratorExp)
if sys.version_info < (3, 12):
    _SCOPES += (ast.ListComp, ast.SetComp, ast.DictComp)
_COMPREHENSIONS = (ast.GeneratorExp, ast.ListComp, ast.SetComp, ast.DictComp)
_BUILTINS = set(dir(builtins))
# names Python itself sets in every module's namespace
_MODULE_NAMES = {"__name__", "__file__", "__doc__", "__spec__", "__loader__", "__package__", "__builtins__", "__path__",
                 "__cached__", "__annotations__", "__dict__"}


def _text(node: ast.AST | None, src: str) -> str | None:
    if node is None:
        return None
    t = ast.get_source_segment(src, node) or ast.unparse(node)
    t = " ".join(t.split())
    return t if len(t) <= MAX_TEXT else t[: MAX_TEXT - 1] + "…"


def _code_lines(src: str) -> set[int]:
    """Lines holding code (not blank, not only a comment), from Python's tokenizer."""
    out: set[int] = set()
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING,
            tokenize.ENDMARKER}
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type not in skip:
            out.update(range(tok.start[0], tok.end[0] + 1))
    return out


class _FileModel(ast.NodeVisitor):
    """One pass over one file's tree: scopes, bindings, uses, statements."""

    def __init__(self, file: str, module: str, src: str, scopes: dict) -> None:
        self.file, self.module, self.src, self.scopes = file, module, src, scopes
        self.stack: list[str] = []

    # -- scopes
    def _open(self, node: ast.AST, name: str) -> str:
        parent = self.stack[-1] if self.stack else None
        sid = self.module if parent is None else f"{parent}.{name}"
        if sid in self.scopes:
            sid = f"{sid}@{node.lineno}:{node.col_offset}"
        self.scopes[sid] = {
            "id": sid, "kind": type(node).__name__, "name": name, "file": self.file,
            "line": getattr(node, "lineno", 1),
            "end_line": getattr(node, "end_lineno", None) or len(self.src.splitlines()),
            "parent": parent, "bindings": [], "uses": [], "attributes": [], "declared": {}, "statements": [],
        }
        return sid

    def _scope_name(self, node: ast.AST) -> str:
        return getattr(node, "name", None) or f"<{type(node).__name__.lower()}>"

    def _bind_scope(self, node_kind: str) -> str:
        """`:=` inside a comprehension binds in the nearest scope that is not a comprehension."""
        if node_kind == "NamedExpr":
            for sid in reversed(self.stack):
                if self.scopes[sid]["kind"] not in {c.__name__ for c in _COMPREHENSIONS}:
                    return sid
        return self.stack[-1]

    def _bind(self, name: str, how: ast.AST, at: ast.AST, value: ast.AST | None = None, **extra) -> None:
        sid = self._bind_scope(type(how).__name__)
        name = self._mangle(name)
        b = {"name": name, "by": type(how).__name__, "line": at.lineno, "col": at.col_offset, **extra}
        if value is not None:
            b["value_type"] = type(value).__name__
            b["value"] = _text(value, self.src)
        self.scopes[sid]["bindings"].append(b)

    def _mangle(self, name: str) -> str:
        """Python's private-name mangling: `__x` inside a class body (or a function in it) becomes `_Class__x`."""
        if not name.startswith("__") or name.endswith("__") or "." in name:
            return name
        for sid in reversed(self.stack):
            if self.scopes[sid]["kind"] == "ClassDef":
                cls = self.scopes[sid]["name"].lstrip("_")
                return f"_{cls}{name}" if cls else name
        return name

    # -- walking
    def visit(self, node: ast.AST) -> None:
        if isinstance(node, ast.stmt) and self.stack:
            # a decorated definition starts at its first decorator
            start = min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))])
            self.scopes[self.stack[-1]]["statements"].append(
                {"type": type(node).__name__, "line": start, "end_line": node.end_lineno})
        super().visit(node)

    def _enter(self, node: ast.AST, visit_inside) -> None:
        self.stack.append(self._open(node, self._scope_name(node)))
        visit_inside()
        self.stack.pop()

    def visit_Module(self, node: ast.Module) -> None:
        self._enter(node, lambda: self.generic_visit(node))

    def _function(self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda) -> None:
        # decorators, defaults, annotations and type parameters are evaluated where the function is defined
        for d in getattr(node, "decorator_list", []):
            self.visit(d)
        a = node.args
        for d in [*a.defaults, *[x for x in a.kw_defaults if x is not None]]:
            self.visit(d)
        if not isinstance(node, ast.Lambda):
            for arg in [*a.posonlyargs, *a.args, *a.kwonlyargs, a.vararg, a.kwarg]:
                if arg is not None and arg.annotation is not None:
                    self.visit(arg.annotation)
            if node.returns is not None:
                self.visit(node.returns)
            self._bind(node.name, node, node, kind="function")

        def inside():
            for kind, args in (("positional-only", a.posonlyargs), ("positional", a.args), ("keyword-only", a.kwonlyargs),
                               ("*args", [a.vararg] if a.vararg else []), ("**kwargs", [a.kwarg] if a.kwarg else [])):
                for arg in args:
                    self._bind(arg.arg, arg, arg, kind=kind)
            body = node.body if isinstance(node.body, list) else [node.body]
            for stmt in body:
                self.visit(stmt)
        self._enter(node, inside)

    visit_FunctionDef = visit_AsyncFunctionDef = visit_Lambda = _function

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        for x in [*node.decorator_list, *node.bases, *node.keywords]:
            self.visit(x)
        self._bind(node.name, node, node, kind="class", bases=[_text(b, self.src) for b in node.bases])

        def inside():
            for stmt in node.body:
                self.visit(stmt)
        self._enter(node, inside)

    def _comprehension(self, node) -> None:
        if not isinstance(node, _SCOPES):          # inlined into the enclosing scope (Python ≥ 3.12)
            return self.generic_visit(node)
        # the first iterable is evaluated in the enclosing scope
        self.visit(node.generators[0].iter)

        def inside():
            for i, g in enumerate(node.generators):
                self.visit(g.target)
                if i:
                    self.visit(g.iter)
                for c in g.ifs:
                    self.visit(c)
            for f in ("elt", "key", "value"):
                if getattr(node, f, None) is not None:
                    self.visit(getattr(node, f))
        self._enter(node, inside)

    visit_GeneratorExp = visit_ListComp = visit_SetComp = visit_DictComp = _comprehension

    # -- bindings
    def _targets(self, target: ast.AST, how: ast.AST, value: ast.AST | None) -> None:
        """Names bound by an assignment-like target; attribute and item targets are recorded, not bound."""
        if isinstance(target, ast.Name):
            self._bind(target.id, how, target, value)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for e in target.elts:
                self._targets(e, how, None)
        elif isinstance(target, ast.Starred):
            self._targets(target.value, how, None)
        elif isinstance(target, ast.Attribute):
            self.scopes[self.stack[-1]]["attributes"].append(
                {"target": _text(target, self.src), "by": type(how).__name__, "line": target.lineno,
                 **({"value_type": type(value).__name__, "value": _text(value, self.src)} if value is not None else {})})

    def visit_Assign(self, node: ast.Assign) -> None:
        self.visit(node.value)
        for t in node.targets:
            self._targets(t, node, node.value if len(node.targets) == 1 else None)
            self._loads_in_target(t)

    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        if node.value is not None:
            self.visit(node.value)
        self.visit(node.annotation)
        self._targets(node.target, node, node.value)
        self._loads_in_target(node.target)

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self.visit(node.value)
        if isinstance(node.target, ast.Name):
            self._use(node.target.id, node.target)
        self._targets(node.target, node, node.value)
        self._loads_in_target(node.target)

    def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
        self.visit(node.value)
        self._bind(node.target.id, node, node.target, node.value)

    def _loop(self, node) -> None:
        self.visit(node.iter)
        self._targets(node.target, node, node.iter)
        self._loads_in_target(node.target)
        for stmt in [*node.body, *node.orelse]:
            self.visit(stmt)

    visit_For = visit_AsyncFor = _loop

    def _with(self, node) -> None:
        for item in node.items:
            self.visit(item.context_expr)
            if item.optional_vars is not None:
                self._targets(item.optional_vars, node, item.context_expr)
                self._loads_in_target(item.optional_vars)
        for stmt in node.body:
            self.visit(stmt)

    visit_With = visit_AsyncWith = _with

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.type is not None:
            self.visit(node.type)
        if node.name:
            self._bind(node.name, node, node, node.type)
        for stmt in node.body:
            self.visit(stmt)

    def visit_comprehension(self, node: ast.comprehension) -> None:   # only reached when inlined
        self.visit(node.iter)
        self._targets(node.target, node, node.iter)
        self._loads_in_target(node.target)
        for c in node.ifs:
            self.visit(c)

    def visit_Import(self, node: ast.Import) -> None:
        for a in node.names:
            self._bind(a.asname or a.name.split(".")[0], node, node, imports=a.name if a.asname else a.name.split(".")[0],
                       module=a.name)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        base = node.module or ""
        if node.level:
            pkg = self.module.split(".")
            if not self.file.endswith("__init__.py"):
                pkg = pkg[:-1]
            pkg = pkg[: len(pkg) - (node.level - 1)] if node.level > 1 else pkg
            base = ".".join([*pkg, base] if base else pkg)
        for a in node.names:
            if a.name == "*":
                self.scopes[self.stack[-1]]["declared"].setdefault("star_import", []).append(base)
                continue
            self._bind(a.asname or a.name, node, node, imports=f"{base}.{a.name}" if base else a.name, module=base)

    def _declare(self, node, kind: str) -> None:
        for n in node.names:
            self.scopes[self.stack[-1]]["declared"][n] = kind

    def visit_Global(self, node: ast.Global) -> None:
        self._declare(node, "global")

    def visit_Nonlocal(self, node: ast.Nonlocal) -> None:
        self._declare(node, "nonlocal")

    def visit_Delete(self, node: ast.Delete) -> None:
        for t in node.targets:
            if isinstance(t, ast.Name):
                self._bind(t.id, node, t)
            else:
                self.visit(t)

    def visit_MatchAs(self, node: ast.MatchAs) -> None:
        if node.pattern is not None:
            self.visit(node.pattern)
        if node.name:
            self._bind(node.name, node, node)

    def visit_MatchStar(self, node: ast.MatchStar) -> None:
        if node.name:
            self._bind(node.name, node, node)

    def visit_MatchMapping(self, node: ast.MatchMapping) -> None:
        self.generic_visit(node)
        if node.rest:
            self._bind(node.rest, node, node)

    def _type_param(self, node) -> None:
        if getattr(node, "bound", None) is not None:
            self.visit(node.bound)
        self._bind(node.name, node, node)

    visit_TypeVar = visit_ParamSpec = visit_TypeVarTuple = _type_param

    # -- uses
    def _use(self, name: str, node: ast.AST) -> None:
        self.scopes[self.stack[-1]]["uses"].append({"name": self._mangle(name), "line": node.lineno, "col": node.col_offset})

    def _loads_in_target(self, target: ast.AST) -> None:
        """Names read inside a target: `a.b = …` reads a, `a[i] = …` reads a and i."""
        if isinstance(target, (ast.Tuple, ast.List)):
            for e in target.elts:
                self._loads_in_target(e)
        elif isinstance(target, ast.Starred):
            self._loads_in_target(target.value)
        elif isinstance(target, (ast.Attribute, ast.Subscript)):
            self.visit(target.value)
            if isinstance(target, ast.Subscript):
                self.visit(target.slice)

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load):
            self._use(node.id, node)
        elif isinstance(node.ctx, ast.Store):      # a target not reached through an assignment rule
            self._bind(node.id, node, node)


# ---------------------------------------------------------------------------------------------- linking


def _resolve_uses(scopes: dict, modules: dict[str, str]) -> None:
    """Each use → the binding it reads, by Python's rules; imports → the module or object they bring in."""
    bound = {sid: {b["name"] for b in s["bindings"]} for sid, s in scopes.items()}
    module_of = {}
    for sid, s in scopes.items():
        m = sid
        while scopes[m]["parent"]:
            m = scopes[m]["parent"]
        module_of[sid] = m
    # a name bound after `global x` is a module name at run time, wherever the binding is written
    for sid, s in scopes.items():
        for name, decl in s["declared"].items():
            if decl == "global" and name in bound[sid]:
                bound[module_of[sid]].add(name)
                scopes[module_of[sid]].setdefault("bound_elsewhere", {}).setdefault(name, []).append(sid)

    def lookup(sid: str, name: str) -> str | None:
        s = scopes[sid]
        decl = s["declared"].get(name)
        if decl == "global":
            return module_of[sid] if name in bound[module_of[sid]] else None
        if name in bound[sid] and decl != "nonlocal":
            return sid
        p = s["parent"]
        while p:                                   # class bodies are skipped by inner scopes
            if scopes[p]["kind"] != "ClassDef" and name in bound[p] and scopes[p]["declared"].get(name) != "global":
                return p
            if scopes[p]["kind"] == "Module" and name in bound[p]:
                return p
            p = scopes[p]["parent"]
        return None

    for sid, s in scopes.items():
        for u in s["uses"]:
            where = lookup(sid, u["name"])
            if where:
                u["binding"] = f"{where}:{u['name']}"
            elif u["name"] in _MODULE_NAMES:
                u["binding"] = f"{module_of[sid]}:{u['name']}"
                u["implicit"] = True
            elif u["name"] in _BUILTINS:
                u["binding"] = f"builtins:{u['name']}"
            elif scopes[module_of[sid]]["declared"].get("star_import"):
                u["binding"] = None
                u["reason"] = "star import"
            else:
                u["binding"] = None
                u["reason"] = "not bound"
        for b in s["bindings"]:
            if "imports" not in b:
                continue
            full = b["imports"]
            if full in modules:
                b["target"] = full                                   # a project module
            elif b.get("module") in modules and f"{b['module']}" != full:
                name = full[len(b["module"]) + 1:]
                b["target"] = f"{b['module']}:{name}" if name in bound.get(b["module"], set()) else None
                if b["target"] is None:
                    b["reason"] = "not bound in that module"
            else:
                b["target"] = f"library:{full}"


def _symtable_check(src: str, file: str, scopes: dict, ids: list[str]) -> dict:
    """Names Python's compiler binds in each scope, against the bindings of the model."""
    try:
        top = symtable.symtable(src, file, "exec")
    except SyntaxError:
        return {"scopes": 0, "missing": [], "extra": []}
    by_key: dict[tuple, list[str]] = {}
    for sid in ids:
        s = scopes[sid]
        kind = {"Module": "module", "ClassDef": "class"}.get(s["kind"], "function")
        name = {"Lambda": "lambda", "GeneratorExp": "genexpr", "ListComp": "listcomp", "SetComp": "setcomp",
                "DictComp": "dictcomp"}.get(s["kind"], s["name"])
        if s["kind"] == "Module":
            name = "top"
        by_key.setdefault((kind, name, s["line"] if s["kind"] != "Module" else 0), []).append(sid)
    missing, extra, unmatched, n = [], [], [], 0

    def walk(t):
        nonlocal n
        typ = t.get_type()
        typ = getattr(typ, "value", typ)
        key = (typ if typ in ("module", "class") else "function", t.get_name(), t.get_lineno())
        cands = by_key.get(key) or []
        if cands:
            n += 1
            sid = cands.pop(0)
            python = {s.get_name() for s in t.get_symbols()
                      if (s.is_assigned() or s.is_imported() or s.is_parameter() or s.is_namespace())
                      and not s.get_name().startswith(".")}
            ours = {b["name"] for b in scopes[sid]["bindings"]}
            missing.extend(f"{sid}:{x}" for x in sorted(python - ours))
            extra.extend(f"{sid}:{x}" for x in sorted(ours - python))
        else:
            unmatched.append(f"{file}:{t.get_lineno()} {typ} {t.get_name()}")
        for c in t.get_children():
            walk(c)

    walk(top)
    return {"scopes": n, "missing": missing, "extra": extra, "unmatched_scopes": unmatched}


def build(root: str | Path) -> dict:
    root = Path(root).resolve()
    scopes: dict[str, dict] = {}
    files, errors, modules = [], [], {}
    sources: dict[str, tuple[str, str, list[str]]] = {}
    for path in find_python_files(root):
        rel = str(path.relative_to(root))
        try:
            with tokenize.open(path) as fh:            # the encoding Python itself would use (BOM, coding line)
                src = fh.read()
        except (SyntaxError, UnicodeDecodeError) as e:
            errors.append({"file": str(path.relative_to(root)), "line": None, "error": f"encoding: {e}"})
            continue
        mod = module_name(root, path)
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            errors.append({"file": rel, "line": e.lineno, "error": e.msg})
            continue
        before = set(scopes)
        _FileModel(rel, mod, src, scopes).visit(tree)
        ids = [s for s in scopes if s not in before]
        modules[mod] = rel
        sources[rel] = (src, mod, ids)

    _resolve_uses(scopes, modules)

    for rel, (src, mod, ids) in sources.items():
        code = _code_lines(src)
        inside: set[int] = set()
        for sid in ids:
            for st in scopes[sid]["statements"]:
                inside.update(range(st["line"], (st["end_line"] or st["line"]) + 1))
        uses = [u for sid in ids for u in scopes[sid]["uses"]]
        files.append({
            "file": rel, "module": mod, "scopes": ids, "code_lines": len(code), "covered_lines": len(code & inside),
            "uncovered": sorted(code - inside),
            "bindings": sum(len(scopes[s]["bindings"]) for s in ids),
            "uses": len(uses), "uses_resolved": sum(1 for u in uses if u.get("binding")),
            "symtable": _symtable_check(src, rel, scopes, ids),
        })

    code = sum(f["code_lines"] for f in files)
    covered = sum(f["covered_lines"] for f in files)
    missing = sum(len(f["symtable"]["missing"]) for f in files)
    extra = sum(len(f["symtable"]["extra"]) for f in files)
    uses = sum(f["uses"] for f in files)
    return {
        "tool": "codebase-analyser/model",
        "root": str(root),
        "python": sys.version.split()[0],
        "summary": {
            "files": len(files), "scopes": len(scopes), "code_lines": code, "covered_lines": covered,
            "line_coverage": round(100 * covered / code, 2) if code else 100.0,
            "bindings": sum(f["bindings"] for f in files),
            "symtable_missing": missing, "symtable_extra": extra,
            "uses": uses, "uses_resolved": sum(f["uses_resolved"] for f in files),
        },
        "files": files,
        "scopes": scopes,
        "errors": errors,
    }


def _print(m: dict, only: str | None) -> None:
    s = m["summary"]
    for f in m["files"]:
        if only and only not in f["file"]:
            continue
        for sid in f["scopes"]:
            sc = m["scopes"][sid]
            print(f"Scope {sc['kind']:<16} {sid}   {sc['file']}:{sc['line']}-{sc['end_line']}")
            for b in sc["bindings"]:
                link = b.get("target") or b.get("reason") or ""
                frm = f"← {b['value_type']} {b['value']}" if b.get("value") else ""
                print(f"   bind {b['name']:<22} {b['by']:<16} line {b['line']:<5} {frm}{('→ ' + link) if link else ''}")
            for a in sc["attributes"]:
                print(f"   attr {a['target']:<22} {a['by']:<16} line {a['line']:<5} ← {a.get('value_type', '')} {a.get('value', '')}")
        print(f"   [{f['file']}] lines {f['covered_lines']}/{f['code_lines']} · symtable missing {len(f['symtable']['missing'])}"
              f" extra {len(f['symtable']['extra'])} · uses resolved {f['uses_resolved']}/{f['uses']}")
    print(f"\n{s['files']} files · {s['scopes']} scopes · {s['bindings']} bindings · lines {s['line_coverage']}%"
          f" · symtable missing {s['symtable_missing']} extra {s['symtable_extra']}"
          f" · uses resolved {s['uses_resolved']}/{s['uses']} · parse errors {len(m['errors'])}")


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description="Scopes and bindings of a Python codebase")
    p.add_argument("path")
    p.add_argument("--file", help="print only files whose path contains this")
    p.add_argument("--out", help="write the model JSON here")
    a = p.parse_args()
    model = build(a.path)
    if a.out:
        Path(a.out).write_text(json.dumps(model, indent=1))
    _print(model, a.file)
