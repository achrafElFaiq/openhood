"""What the source already says about its data: a run that only confirms it teaches nothing.

Reads the annotations of functions and classes as they are written; nothing is imported or evaluated.
"""

from __future__ import annotations

import ast
import copy
import re

SURE = "sure"                                                    # said somewhere else: a class of a library, an alias
_LIST = {"list", "List", "set", "Set", "frozenset", "FrozenSet", "tuple", "Tuple", "Sequence", "MutableSequence", "Iterable",
         "Collection", "AbstractSet", "deque"}
_DICT = {"dict", "Dict", "Mapping", "MutableMapping", "defaultdict", "OrderedDict"}
_SAME = {"Annotated", "Required", "NotRequired", "ReadOnly", "Final", "ClassVar"}
_PLAIN = {"str": {"str"}, "int": {"int"}, "float": {"float", "int"}, "complex": {"complex", "float", "int"}, "bool": {"bool"},
          "bytes": {"bytes"}}
# bases that add no field
_ROOTS = {"BaseModel", "TypedDict", "Enum", "str", "int", "Protocol", "ABC", "Generic", "object", "NamedTuple", "StrEnum",
          "IntEnum"}
_STEP = re.compile(r"\.([^.\[\]{}<>]+)|(\[\])|(\{\})|<([^<>]+)>")


def _name(node) -> str:
    return node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""


def _args(node) -> list:
    return node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]


def _inside(container: str, node):
    """tuple[node], dict[node]."""
    return ast.Subscript(ast.Name(container), node)


def _self(node, owner: str | None):
    """`Self` is the class it is written in."""
    if node is None or owner is None or not any(_name(x) == "Self" for x in ast.walk(node)):
        return node

    class Named(ast.NodeTransformer):
        def visit_Name(self, x):
            return ast.Name(owner) if x.id == "Self" else x

        def visit_Attribute(self, x):
            return ast.Name(owner) if x.attr == "Self" else x
    return Named().visit(copy.deepcopy(node))


def types_of(node) -> list:
    """The types an annotation allows, one by one."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        try:
            return types_of(ast.parse(node.value.strip(), mode="eval").body)
        except (SyntaxError, ValueError):
            return []
    if isinstance(node, ast.BinOp):
        return types_of(node.left) + types_of(node.right)
    if isinstance(node, ast.Subscript):
        name = _name(node.value)
        if name == "Optional":
            return [*types_of(node.slice), ast.Constant(None)]
        if name == "Union":
            return [x for a in _args(node) for x in types_of(a)]
        if name in _SAME:
            return types_of(_args(node)[0])
        if name == "Literal":
            return [ast.Name(type(a.value).__name__) if isinstance(a, ast.Constant) and a.value is not None else a
                    for a in _args(node)]
    return [] if node is None or _name(node) in ("Any", "object") else [node]


class Declared:
    def __init__(self, files_of):
        """`files_of(class name)`: [(file, tree)] of the project files that may hold it. Read when an annotation names the class."""
        self.files_of, self.asked, self.files = files_of, set(), set()
        self.classes: dict[str, tuple[dict, list]] = {}          # name -> (its fields, its bases)
        # (file, name, nth) -> (its arguments, what it returns)
        self.functions: dict[tuple[str, str, int], tuple[dict, list]] = {}

    def _has(self, cls: str) -> bool:
        if cls not in self.asked:
            self.asked.add(cls)
            for file, tree in self.files_of(cls):
                self.read(file, tree)
        return cls in self.classes

    def read(self, file: str, tree) -> None:
        if file in self.files:
            return
        self.files.add(file)
        seen: dict[str, int] = {}

        def walk(node, pre, owner=None):
            for c in ast.iter_child_nodes(node):
                if isinstance(c, ast.expr):
                    continue
                if isinstance(c, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    q, a = pre + c.name, c.args
                    seen[q] = seen.get(q, 0) + 1
                    plain = [*a.posonlyargs, *a.args]
                    default = dict(zip([x.arg for x in plain][len(plain) - len(a.defaults):], a.defaults)) | {x.arg: d
                            for x, d in zip(a.kwonlyargs, a.kw_defaults) if d}
                    given = {x.arg: self._with(_self(x.annotation, owner), default.get(x.arg)) for x in [*plain, *a.kwonlyargs]}
                    if a.vararg and a.vararg.annotation:
                        given[a.vararg.arg] = [_inside("tuple", _self(a.vararg.annotation, owner))]
                    if a.kwarg and a.kwarg.annotation:
                        each = _self(a.kwarg.annotation, owner)
                        whole = isinstance(each, ast.Subscript) and _name(each.value) == "Unpack"      # a TypedDict: all of them
                        given[a.kwarg.arg] = types_of(each.slice) if whole else [_inside("dict", each)]
                    self.functions[file, q, seen[q]] = given, types_of(_self(c.returns, owner))
                    walk(c, f"{q}.<locals>.")
                elif isinstance(c, ast.ClassDef):
                    fields = {x.target.id: self._with(x.annotation, x.value) for x in c.body if isinstance(x, ast.AnnAssign)
                              and isinstance(x.target, ast.Name)}
                    for k in {c.name, (pre + c.name).replace("<locals>.", "")}:
                        old = self.classes.get(k, ({}, []))      # two classes of one name: what either says
                        self.classes[k] = {n: old[0].get(n, []) + fields.get(n, [])
                                           for n in {**old[0],
                                                     **fields}}, old[1] + [_name(b.value if isinstance(b, ast.Subscript) else b)
                                                             for b in c.bases]
                    walk(c, f"{pre}{c.name}.", c.name)
                else:
                    walk(c, pre, owner)
        walk(tree, "")

    @staticmethod
    def _with(annotation, default) -> list:
        found = types_of(annotation)
        return [*found, default] if found and isinstance(default, ast.Constant) and default.value is None else found

    def _field(self, cls: str, name: str, above=()) -> list:
        if not self._has(cls):
            return [] if cls in _ROOTS else [SURE]
        fields, bases = self.classes[cls]
        return fields[name] if name in fields else [x for b in bases if b not in above
                                                    for x in self._field(b, name, (*above, cls))]

    def _into(self, t, step) -> list:
        """The types of what is inside a value of type `t`."""
        name, items, names, cls = step
        if cls:
            return [ast.Name(cls)]
        if t == SURE:
            return [SURE]
        own = _name(t.value if isinstance(t, ast.Subscript) else t)
        if own in _LIST | _DICT | set(_PLAIN) or isinstance(t, ast.Constant):
            if not isinstance(t, ast.Subscript):
                return []
            return ([x for a in _args(t) for x in types_of(a)] if own in _LIST and items else types_of(_args(t)[-1])
                    if own in _DICT and not items else [])
        if name:
            return self._field(own, name)
        return [] if self._has(own) else [SURE]

    def says(self, types: list, path: str, type: str, loose: bool = False) -> bool:
        """Is `type` at `path` (".items[].price") what `types` announces? `loose`: JSON, where a date is a text."""
        if type in ("…", "cycle"):
            return True
        for step in _STEP.findall(path):
            types = [x for t in types or ([None] if step[3] else []) for x in self._into(t, step)]
        if type == "absent" or loose:
            return bool(types)
        return any(self._is(t, type) for t in types)

    def _is(self, t, type: str) -> bool:
        if t == SURE:
            return True
        if isinstance(t, ast.Constant):
            return t.value is None and type == "null"
        own = _name(t.value if isinstance(t, ast.Subscript) else t)
        if own in _PLAIN:
            return type in _PLAIN[own]
        if own in _LIST:
            return type in ("list", "tuple", "set", "frozenset")
        data = type.startswith(("object", "map["))
        if own in _DICT:
            return data
        if own == type.rsplit(".", 1)[-1] or own == "Callable":
            return True
        # an alias: only its own class could say more
        return data if self._has(own) else type != "null" and (data or type.islower())
