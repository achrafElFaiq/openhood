"""A file's abstract syntax tree (Python's own `ast`), as nested JSON for drawing."""

from __future__ import annotations

import ast

MAX_SRC = 200

# what a node's own label shows, read from its fields
_OPS = {
    "Add": "+", "Sub": "-", "Mult": "*", "MatMult": "@", "Div": "/", "Mod": "%", "Pow": "**", "LShift": "<<",
    "RShift": ">>", "BitOr": "|", "BitXor": "^", "BitAnd": "&", "FloorDiv": "//", "And": "and", "Or": "or",
    "Invert": "~", "Not": "not", "UAdd": "+", "USub": "-", "Eq": "==", "NotEq": "!=", "Lt": "<", "LtE": "<=",
    "Gt": ">", "GtE": ">=", "Is": "is", "IsNot": "is not", "In": "in", "NotIn": "not in",
}


def _label(node: ast.AST) -> str | None:
    for f in ("name", "id", "arg", "attr", "module"):
        v = getattr(node, f, None)
        if isinstance(v, str):
            if isinstance(node, ast.ImportFrom):
                return "." * node.level + v
            if isinstance(node, ast.alias) and node.asname:
                return f"{v} as {node.asname}"
            return v
    if isinstance(node, ast.ImportFrom):
        return "." * node.level
    if isinstance(node, ast.Constant):
        r = repr(node.value)
        return r if len(r) <= 40 else r[:39] + "…"
    op = getattr(node, "op", None)
    if op is not None:
        return _OPS.get(type(op).__name__)
    if isinstance(node, ast.Compare):
        return " ".join(_OPS.get(type(o).__name__, "") for o in node.ops)
    return None


def _ctx(node: ast.AST) -> str | None:
    c = getattr(node, "ctx", None)
    return {"Load": "read", "Store": "write", "Del": "delete"}.get(type(c).__name__) if c is not None else None


def _tree(node: ast.AST, src: str, field: str | None) -> dict:
    out: dict = {"type": type(node).__name__}
    if field:
        out["field"] = field
    label = _label(node)
    if label:
        out["label"] = label
    ctx = _ctx(node)
    if ctx:
        out["ctx"] = ctx
    if hasattr(node, "lineno"):
        out["line"], out["end_line"] = node.lineno, node.end_lineno
        seg = ast.get_source_segment(src, node)
        if seg:
            out["src"] = seg if len(seg) <= MAX_SRC else seg[:MAX_SRC] + "…"
    kids = []
    for name, value in ast.iter_fields(node):
        items = value if isinstance(value, list) else [value]
        for v in items:
            # operators and load/store markers are shown on their parent, not as nodes
            if isinstance(v, ast.AST) and not isinstance(v, (ast.expr_context, ast.operator, ast.boolop, ast.unaryop, ast.cmpop)):
                kids.append(_tree(v, src, name))
    if kids:
        out["kids"] = kids
    return out


def file_tree(src: str) -> dict:
    """The tree of one file; a file that does not parse gives the error and its line."""
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return {"type": "Module", "error": e.msg, "line": e.lineno}
    out = _tree(tree, src, None)
    out["lines"] = len(src.splitlines())
    return out
