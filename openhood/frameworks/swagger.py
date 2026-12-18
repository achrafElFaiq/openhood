"""What Swagger says about each route, read from the code: the rules FastAPI applies in `openapi/utils.py` and
`dependencies/utils.py`, on the source instead of the running app.

A setting has the default the code gives it; a value that cannot be read is given as it is written. Not covered: callbacks, webhooks,
custom operation id functions.
"""

from __future__ import annotations

import ast
import http.client
import inspect
import operator
import re
import sys
from http import HTTPStatus
from types import SimpleNamespace

_PARAMS = {"Path": "path", "Query": "query", "Header": "header", "Cookie": "cookie", "Body": "body", "Form": "form", "File": "file"}
_LIMITS = ("gt", "ge", "lt", "le", "multiple_of", "min_length", "max_length", "pattern", "regex", "max_digits", "decimal_places")
_ANNOTATED_TYPES = {"Gt": "gt", "Ge": "ge", "Lt": "lt", "Le": "le", "MultipleOf": "multiple_of", "MinLen": "min_length", "MaxLen": "max_length"}
_INJECTED = {"Request", "WebSocket", "HTTPConnection", "Response", "BackgroundTasks", "SecurityScopes"}
_CONTAINERS = {"list", "dict", "set", "tuple", "frozenset", "List", "Dict", "Set", "Tuple", "FrozenSet", "Sequence", "MutableSequence", "Mapping",
               "MutableMapping", "Deque", "deque", "DefaultDict", "defaultdict", "OrderedDict", "Counter"}
_STREAMS = {"Iterator", "Iterable", "Generator", "AsyncIterator", "AsyncIterable", "AsyncGenerator"}
_MEDIA = {"JSONResponse": "application/json", "ORJSONResponse": "application/json", "UJSONResponse": "application/json",
          "HTMLResponse": "text/html", "PlainTextResponse": "text/plain", "EventSourceResponse": "text/event-stream"}
_RANGES = {"1XX": "Information", "2XX": "Success", "3XX": "Redirection", "4XX": "Client Error", "5XX": "Server Error", "DEFAULT": "Default Response"}
_SCHEMES = {"HTTPBearer": ("http", "bearer"), "HTTPBasic": ("http", "basic"), "HTTPDigest": ("http", "digest"), "HTTPBase": ("http", ""),
            "APIKeyHeader": ("apiKey", "header"), "APIKeyQuery": ("apiKey", "query"), "APIKeyCookie": ("apiKey", "cookie"),
            "OAuth2PasswordBearer": ("oauth2", "password"), "OAuth2AuthorizationCodeBearer": ("oauth2", "authorizationCode"), "OAuth2": ("oauth2", ""),
            "OpenIdConnect": ("openIdConnect", "")}
_NO_BODY = {204, 205, 304}
_MATH = {ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv}
_NAMED_LIMITS = {"PositiveInt": {"gt": 0}, "PositiveFloat": {"gt": 0}, "NegativeInt": {"lt": 0}, "NegativeFloat": {"lt": 0}, "NonNegativeInt": {"ge": 0},
                 "NonNegativeFloat": {"ge": 0}, "NonPositiveInt": {"le": 0}, "NonPositiveFloat": {"le": 0}}
_SEQUENCES = _CONTAINERS - {"dict", "Dict", "Mapping", "MutableMapping", "DefaultDict", "defaultdict", "OrderedDict", "Counter"}


class Unknown(Exception):
    """A value the code does not state."""


def _kw(call: ast.Call | None, name: str) -> ast.AST | None:
    return next((k.value for k in call.keywords if k.arg == name), None) if call else None


def _camel(name: str) -> str:
    if re.match("^[a-z]+[A-Za-z0-9]*$", name) and not re.search(r"\d[a-z]+", name):
        return name
    s = _pascal(name)
    return re.sub("(^_*[A-Z])", lambda m: m.group(1).lower(), s)


def _pascal(name: str) -> str:
    return re.sub("([0-9A-Za-z])_(?=[0-9A-Z])", lambda m: m.group(1), name.title())


def reader(c: SimpleNamespace) -> SimpleNamespace:
    """c: what the route extraction knows (scopes S, resolve, same, target, written, classes, returned, method, class_of, deps, param_deps)."""
    S, resolve, same, target = c.S, c.resolve, c.same, c.target
    models: dict[str, dict] = {}

    # ---- values
    def value(scope: str, e: ast.AST, seen: frozenset = frozenset()):
        """The constant an expression is, names followed."""
        if isinstance(e, ast.Constant):
            return e.value
        if isinstance(e, (ast.List, ast.Tuple, ast.Set)):
            return [value(scope, x, seen) for x in e.elts]
        if isinstance(e, ast.Dict):
            out = {}
            for k, v in zip(e.keys, e.values):
                if k is None:
                    out.update(value(scope, v, seen))
                else:
                    out[value(scope, k, seen)] = value(scope, v, seen)
            return out
        if isinstance(e, ast.JoinedStr):
            if any(isinstance(p, ast.FormattedValue) and (p.format_spec or p.conversion != -1) for p in e.values):
                raise Unknown
            return "".join(str(value(scope, p.value if isinstance(p, ast.FormattedValue) else p, seen)) for p in e.values)
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub):
            v = value(scope, e.operand, seen)
            if isinstance(v, (int, float)):
                return -v
        if isinstance(e, ast.BinOp):
            a, b = value(scope, e.left, seen), value(scope, e.right, seen)
            if type(e.op) in _MATH and all(type(v) in (int, float) for v in (a, b)) and (b or not isinstance(e.op, (ast.Div, ast.FloorDiv))):
                return _MATH[type(e.op)](a, b)
            if isinstance(e.op, ast.BitOr) and isinstance(a, dict) and isinstance(b, dict):
                return {**a, **b}
            if isinstance(e.op, ast.Add) and type(a) is type(b) and isinstance(a, (str, list, int, float)):
                return a + b
        if isinstance(e, (ast.Name, ast.Attribute)):
            key = resolve(scope, e) or ""
            if key.startswith("library:"):
                if m := re.search(r"status\.(?:HTTP|WS)_(\d+)\w*$", key):
                    return int(m[1])
                if m := re.search(r"HTTPStatus\.(\w+?)(?:\.value)?$", key):
                    if m[1] in HTTPStatus.__members__:
                        return int(HTTPStatus[m[1]])
                raise Unknown
            if isinstance(e, ast.Attribute):
                if e.attr == "value":
                    return value(scope, e.value, seen)
                if (cls := target(resolve(scope, e.value))) in c.classes and family(cls) == "enum":
                    for name, v in members(cls):
                        if name == e.attr:
                            return value(cls, v, seen)
                cls = c.class_of(scope, e.value)                   # settings.api_prefix: the default its class states
                if cls and any(n.endswith(".BaseSettings") for n in kin(cls)) and e.attr in (own := fields(cls)):
                    at, _, default, _ = own[e.attr]
                    if (m := marker(at, default)):
                        at, default = m[1], m[2].args[0] if m[2].args else _kw(m[2], "default")
                    if default is not None and (cls, e.attr) not in seen and not (isinstance(default, ast.Constant) and default.value is Ellipsis):
                        return value(at, default, seen | {(cls, e.attr)})
            given = same.get(key, [])
            if len(given) == 1 and key not in seen:
                return value(*given[0], seen | {key})
        if isinstance(e, ast.Call) and len(e.args) == 2 and resolve(scope, e.func) in ("library:os.getenv", "library:os.environ.get"):
            return value(scope, e.args[1], seen)                   # the default when the variable is not set
        raise Unknown

    def read(scope: str, e: ast.AST | None, default=None):
        """The value, or the code when it is not a constant."""
        if e is None:
            return default
        try:
            return value(scope, e)
        except (Unknown, TypeError, ValueError):
            return ast.unparse(e)

    # ---- types
    def name_of(scope: str, e: ast.AST) -> str:
        """The full name of a type: a project class id, 'typing.List', 'builtins.int'."""
        if isinstance(e, ast.Subscript):
            e = e.value
        if isinstance(e, ast.Call):                                # conlist(int, min_length=1)
            e = e.func
        outer = S[scope]["parent"] if S[scope]["kind"] == "ClassDef" else None      # `date: date` in a class is the outer date
        key = (resolve(outer, e) if outer else None) or resolve(scope, e)
        if key is None:
            return f"builtins.{e.id}" if isinstance(e, ast.Name) else ""
        return key.removeprefix("library:") if key.startswith("library:") else target(key) or key

    def plain(scope: str, e: ast.AST | None, seen: frozenset = frozenset()) -> tuple[str, ast.AST | None, list]:
        """A type without its Annotated[...] and aliases, and what Annotated says about it."""
        if isinstance(e, ast.Constant) and isinstance(e.value, str):
            try:
                return plain(scope, ast.parse(e.value.strip(), mode="eval").body, seen)
            except SyntaxError:
                return scope, e, []
        if isinstance(e, ast.Subscript) and name_of(scope, e).endswith(".Annotated") and isinstance(e.slice, ast.Tuple):
            s, t, meta = plain(scope, e.slice.elts[0], seen)
            return s, t, meta + [(scope, x) for x in e.slice.elts[1:]]
        if isinstance(e, (ast.Name, ast.Attribute)):
            outer = S[scope]["parent"] if S[scope]["kind"] == "ClassDef" else None
            key = (resolve(outer, e) if outer else None) or resolve(scope, e)
            given = same.get(key, [])
            if len(given) == 1 and key not in seen and isinstance(given[0][1], (ast.Name, ast.Attribute, ast.Subscript, ast.BinOp)):
                return plain(*given[0], seen | {key})
        return scope, e, []

    def union(scope: str, e: ast.AST | None) -> list[tuple[str, ast.AST]]:
        """The members of X | Y, Optional[X], Union[X, Y]; None left out."""
        scope, e, _ = plain(scope, e)
        if e is None or isinstance(e, ast.Constant) and e.value is None:
            return []
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.BitOr):
            return union(scope, e.left) + union(scope, e.right)
        if isinstance(e, ast.Subscript) and name_of(scope, e) in ("typing.Optional", "typing.Union", "typing_extensions.Optional", "typing_extensions.Union"):
            return [m for x in (e.slice.elts if isinstance(e.slice, ast.Tuple) else [e.slice]) for m in union(scope, x)]
        return [(scope, e)]

    def kin(cls: str, seen: frozenset = frozenset()) -> set[str]:
        """The library classes a project class is built on."""
        if cls not in c.classes or cls in seen:
            return set()
        scope, node = c.classes[cls]
        out = {"dataclass" for d in node.decorator_list
               if name_of(scope, d.func if isinstance(d, ast.Call) else d).endswith("dataclasses.dataclass")}
        for b in node.bases:
            n = name_of(scope, b)
            out |= kin(n, seen | {cls}) if n in c.classes else {n}
        return out

    def family(cls: str) -> str | None:
        """'enum', 'model' (its fields are data) or None for an ordinary class."""
        names = kin(cls)
        if any(n.startswith("enum.") for n in names):
            return "enum"
        data = {"dataclass", "typing.TypedDict", "typing_extensions.TypedDict", "typing.NamedTuple"}
        return "model" if names & data or any(n.split(".")[0] not in sys.stdlib_module_names and not n.startswith(("builtins.", "fastapi.", "starlette."))
                                              for n in names if "." in n and n != "dataclass") else None

    def is_file(scope: str, e: ast.AST | None) -> bool:
        for s, x in union(scope, e):
            n = name_of(s, x)                                      # FastAPI reads a bare `list` (no item type) as files
            if not isinstance(x, ast.Subscript) and (n.split(".")[0] in ("builtins", "typing", "collections") and n.rsplit(".", 1)[-1] in _SEQUENCES
                                                     or n in c.classes and "typing.NamedTuple" in kin(n)):
                return True
            inner = x.slice if isinstance(x, ast.Subscript) and name_of(s, x).rsplit(".", 1)[-1] in _CONTAINERS else x
            if name_of(s, inner).endswith(".UploadFile") and name_of(s, inner).startswith(("fastapi.", "starlette.")):
                return True
        return False

    def is_data(scope: str, e: ast.AST | None) -> bool:
        """FastAPI's field_annotation_is_complex: read from the body rather than the query."""
        for s, x in union(scope, e):
            n = name_of(s, x)
            root, last = n.split(".")[0], n.rsplit(".", 1)[-1]
            if n in c.classes:
                if family(n) == "model":
                    return True
            elif ":" in n:
                made = same.get(n, [])                             # X = create_model("X", ...)
                if len(made) == 1 and isinstance(made[0][1], ast.Call) and name_of(*made[0]).endswith("pydantic.create_model"):
                    return True
            elif root in sys.stdlib_module_names or root == "builtins":
                if last in _CONTAINERS:
                    return True
            elif root.startswith("pydantic"):
                if last in ("BaseModel", "RootModel", "conlist", "conset", "confrozenset"):
                    return True
            elif n:
                return True
        return False

    def model_in(scope: str, e: ast.AST | None) -> str | None:
        """The project model a parameter is, alone or optional."""
        found = [n for s, x in union(scope, e) if (n := name_of(s, x)) in c.classes and family(n) == "model"]
        return found[0] if len(found) == 1 == len(union(scope, e)) else None

    def type_of(scope: str, e: ast.AST | None) -> dict:
        """{type: as written, without Annotated; refs: the project models and enums in it}."""
        if e is None:
            return {"type": "", "refs": []}
        refs: list[str] = []

        def clean(scope, e):
            s, e, _ = plain(scope, e)
            if isinstance(e, (ast.Name, ast.Attribute)):
                n = name_of(s, e)
                if n in c.classes and family(n):
                    describe(n)
                    refs.append(n)
                return ast.unparse(e)
            if isinstance(e, ast.Subscript):
                if name_of(s, e).endswith(".Literal"):
                    return ast.unparse(e)
                inner = ", ".join(clean(s, x) for x in (e.slice.elts if isinstance(e.slice, ast.Tuple) else [e.slice]))
                return f"{clean(s, e.value)}[{inner}]"
            if isinstance(e, ast.BinOp) and isinstance(e.op, ast.BitOr):
                return f"{clean(s, e.left)} | {clean(s, e.right)}"
            if isinstance(e, ast.List):
                return f"[{', '.join(clean(s, x) for x in e.elts)}]"
            return ast.unparse(e)
        return {"type": clean(scope, e), "refs": list(dict.fromkeys(refs))}

    # ---- fields: parameters and model attributes
    def marker(scope: str, e: ast.AST | None, seen: frozenset = frozenset()) -> tuple[str, str, ast.Call] | None:
        """Query(...), Body(...), Field(...), field(...): (which, scope, call), names followed."""
        if isinstance(e, ast.Call):
            n = name_of(scope, e.func)
            root, last = n.split(".")[0], n.rsplit(".", 1)[-1]
            if root == "fastapi" and last in _PARAMS:
                return _PARAMS[last], scope, e
            if last in ("Field", "field") and root in ("pydantic", "sqlmodel", "dataclasses"):
                return "field", scope, e
        elif isinstance(e, (ast.Name, ast.Attribute)):
            key = resolve(scope, e)
            given = same.get(key, [])
            if len(given) == 1 and key not in seen:
                return marker(*given[0], seen | {key})
        return None

    def inner_meta(scope: str, e: ast.AST | None) -> list:
        """What Annotated says inside Optional[...] / X | Y."""
        s, t, meta = plain(scope, e)
        if isinstance(t, ast.BinOp) and isinstance(t.op, ast.BitOr):
            return meta + inner_meta(s, t.left) + inner_meta(s, t.right)
        if isinstance(t, ast.Subscript) and name_of(s, t).rsplit(".", 1)[-1] in ("Optional", "Union"):
            return meta + [m for x in (t.slice.elts if isinstance(t.slice, ast.Tuple) else [t.slice]) for m in inner_meta(s, x)]
        return meta

    def field(name: str, scope: str, annotation: ast.AST | None, default: ast.AST | None, at: str | None = None) -> dict:
        """One field: its type, whether it is required, its default, and what Query(...) / Field(...) say about it."""
        s, t, meta = plain(scope, annotation)
        notes = [m for sc, x in meta if (m := marker(sc, x))]
        given = marker(at or scope, default)
        f = {"name": name, **type_of(s, t), "required": default is None, "default": None, "description": None, "limits": {}, "deprecated": False}
        first = None
        if given:
            _, gs, call = given
            first = call.args[0] if call.args else _kw(call, "default")
            f["required"] = first is None and _kw(call, "default_factory") is None
            notes.append(given)
        elif default is not None:
            first, gs = default, at or scope
        else:
            for _, ns, call in notes:                              # Annotated[..., Field(default_factory=list)]
                if _kw(call, "default") is not None or _kw(call, "default_factory") is not None:
                    first, gs, f["required"] = _kw(call, "default"), ns, False
        if isinstance(first, ast.Constant) and first.value is Ellipsis:
            f["required"] = True
        elif first is not None and not (isinstance(first, ast.Constant) and first.value is None):
            v = read(gs, first)
            f["default"] = v if isinstance(v, str) and not isinstance(first, ast.Constant) else ast.unparse(first) if isinstance(first, ast.Constant) else repr(v)
        for sc, x in union(s, t):                                  # PositiveInt, conint(gt=3)
            n = name_of(sc, x)
            if n.startswith("pydantic"):
                f["limits"].update(_NAMED_LIMITS.get(n.rsplit(".", 1)[-1], {}))
                if isinstance(x, ast.Call):
                    f["limits"].update({k.arg: read(sc, k.value) for k in x.keywords if k.arg in _LIMITS})
        deeper = [m for m in inner_meta(scope, annotation) if m not in meta]
        for sc, x in deeper:
            if (m := marker(sc, x)):
                f["limits"].update({k.arg: read(sc, k.value) for k in m[2].keywords if k.arg in _LIMITS})
        for sc, x in [*meta, *deeper]:                             # annotated_types.Ge(1), StringConstraints(min_length=1)
            if isinstance(x, ast.Call) and not marker(sc, x):
                last = name_of(sc, x.func).rsplit(".", 1)[-1]
                if last in _ANNOTATED_TYPES and x.args:
                    f["limits"][_ANNOTATED_TYPES[last]] = read(sc, x.args[0])
                elif last == "Len" and x.args:
                    f["limits"].update(zip(("min_length", "max_length"), (read(sc, a) for a in x.args)))
                elif last in ("StringConstraints", "Interval", "Len"):
                    f["limits"].update({k.arg: read(sc, k.value) for k in x.keywords if k.arg in _LIMITS})
        f["kind"] = next((k for k, _, _ in notes if k != "field"), None)
        f["shown"], f["embed"], f["media"], f["dashes"], f["in_name"], f["out_name"] = True, False, None, True, None, None
        for _, ns, call in notes:
            for k in call.keywords:
                if k.arg in _LIMITS:
                    f["limits"]["pattern" if k.arg == "regex" else k.arg] = read(ns, k.value)
                elif k.arg in ("description", "title"):
                    f[k.arg] = read(ns, k.value)
                elif k.arg == "alias":
                    f["in_name"] = f["in_name"] or read(ns, k.value)
                    f["out_name"] = f["out_name"] or read(ns, k.value)
                elif k.arg == "validation_alias":
                    v = k.value.args[0] if isinstance(k.value, ast.Call) and name_of(ns, k.value.func).endswith(".AliasChoices") and k.value.args else k.value
                    if not isinstance(v, ast.Call) and isinstance(v := read(ns, v), str):
                        f["in_name"] = v
                elif k.arg == "serialization_alias":
                    f["out_name"] = read(ns, k.value)
                elif k.arg == "deprecated":
                    f["deprecated"] = bool(read(ns, k.value))
                elif k.arg == "include_in_schema":
                    f["shown"] = read(ns, k.value) is not False
                elif k.arg == "exclude" and read(ns, k.value) is True:
                    f["hidden_out"] = True
                elif k.arg == "embed":
                    f["embed"] = read(ns, k.value) is True
                elif k.arg == "media_type":
                    f["media"] = read(ns, k.value)
                elif k.arg == "convert_underscores":
                    f["dashes"] = read(ns, k.value) is not False
                elif k.arg in ("example", "examples", "openapi_examples"):
                    f["examples"] = read(ns, k.value)
        return f

    def members(cls: str) -> list[tuple[str, ast.AST]]:
        out, count = [], 0
        for n in c.classes[cls][1].body:
            if not isinstance(n, ast.Assign):
                continue
            pairs = [(t, n.value) for t in n.targets if isinstance(t, ast.Name)]
            for t in n.targets:                                    # A, B = "a", "b"
                if isinstance(t, ast.Tuple) and isinstance(n.value, ast.Tuple):
                    pairs += zip(t.elts, n.value.elts)
            for t, v in pairs:
                if not isinstance(t, ast.Name) or t.id.startswith("_"):
                    continue
                if isinstance(v, ast.Call) and name_of(cls, v.func) == "enum.auto":
                    count += 1
                    v = ast.Constant(t.id.lower() if "enum.StrEnum" in kin(cls) else count)
                elif isinstance(v, ast.Constant) and isinstance(v.value, int):
                    count = max(count, v.value)
                out.append((t.id, v))
        return out

    def rename(cls: str, seen: frozenset = frozenset()) -> tuple | None:
        """The alias_generator of a model's config, its own or inherited: (names in requests, names in responses)."""
        if cls not in c.classes or cls in seen:
            return None
        scope, node = c.classes[cls]
        g = next((k.value for k in node.keywords if k.arg == "alias_generator"), None)
        for n in node.body:
            if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "model_config" for t in n.targets):
                v = n.value
                if not isinstance(v, (ast.Call, ast.Dict)):        # model_config = SHARED
                    given = same.get(resolve(scope, v), []) if isinstance(v, (ast.Name, ast.Attribute)) else []
                    v = given[0][1] if len(given) == 1 else None
                if isinstance(v, ast.Call):
                    g = _kw(v, "alias_generator") or g
                elif isinstance(v, ast.Dict):
                    g = next((x for k, x in zip(v.keys, v.values) if isinstance(k, ast.Constant) and k.value == "alias_generator"), g)
            elif isinstance(n, ast.ClassDef) and n.name == "Config":
                g = next((x.value for x in n.body if isinstance(x, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "alias_generator" for t in x.targets)), g)
        if g is not None:
            def known(e):
                return {"to_camel": _camel, "to_pascal": _pascal}.get(name_of(scope, e).rsplit(".", 1)[-1]) if e is not None and name_of(scope, e).startswith("pydantic.") else None
            if isinstance(g, ast.Call) and name_of(scope, g).endswith(".AliasGenerator"):
                both = known(_kw(g, "alias") or (g.args[0] if g.args else None))
                return known(_kw(g, "validation_alias")) or both, known(_kw(g, "serialization_alias")) or both
            return known(g), known(g)
        return next((r for b in node.bases if (r := rename(name_of(scope, b), seen | {cls}))), None)

    def fields(cls: str, seen: frozenset = frozenset()) -> dict[str, tuple]:
        """Every field of a model, inherited ones first: name -> (class, annotation, default)."""
        if cls not in c.classes or cls in seen:
            return {}
        scope, node = c.classes[cls]
        out: dict[str, tuple] = {}
        for b in reversed(node.bases):
            out.update(fields(name_of(scope, b), seen | {cls}))
        partial = any(k.arg == "total" and isinstance(k.value, ast.Constant) and k.value.value is False for k in node.keywords)
        for n in node.body:
            if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and not n.target.id.startswith("_"):
                kind = name_of(cls, n.annotation).rsplit(".", 1)[-1] if isinstance(n.annotation, (ast.Name, ast.Attribute, ast.Subscript)) else ""
                made = name_of(cls, n.value.func) if isinstance(n.value, ast.Call) else ""
                if kind in ("ClassVar", "InitVar") or made.endswith((".Relationship", ".PrivateAttr")) or n.target.id == "model_config":
                    continue
                out[n.target.id] = (cls, n.annotation, n.value, partial)
            elif isinstance(n, ast.Assign):                        # a new default for an inherited field
                for t in n.targets:
                    if isinstance(t, ast.Name) and t.id in out:
                        out[t.id] = (*out[t.id][:2], n.value, False)
        return out

    def describe(cls: str) -> None:
        if cls in models:
            return
        sc, (scope, node) = S[cls], c.classes[cls]
        m = models[cls] = {"name": sc["name"], "file": sc["file"], "line": sc["line"], "kind": family(cls), "doc": ast.get_docstring(node) or "", "fields": []}
        if m["kind"] == "enum":
            m["values"] = [read(cls, v) for _, v in members(cls)]
            return
        as_in, as_out = rename(cls) or (None, None)
        for name, (at, annotation, default, partial) in fields(cls).items():
            f = field(name, at, annotation, default)
            m["fields"].append({**_public(f), "name": f["in_name"] or (as_in(name) if as_in else name), "out_name": f["out_name"] or (as_out(name) if as_out else name),
                                "required": f["required"] and not partial and not name_of(at, annotation).endswith(".NotRequired"), "hidden_out": f.get("hidden_out", False)})
        for n in node.body:                                        # @computed_field: in responses only
            made = next((d for d in getattr(n, "decorator_list", []) if name_of(scope, d).endswith("pydantic.computed_field")), None)
            if made is not None and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                alias = read(cls, _kw(made, "alias")) if isinstance(made, ast.Call) else None
                m["fields"].append({"name": n.name, "out_name": alias or (as_out(n.name) if as_out else n.name), **type_of(cls, n.returns), "required": True, "default": None,
                                    "description": ast.get_docstring(n), "limits": {}, "deprecated": False, "computed": True})

    def _public(f: dict) -> dict:
        keep = {k: f[k] for k in ("name", "type", "refs", "required", "default", "description", "limits", "deprecated")}
        return keep | {k: f[k] for k in ("title", "examples") if f.get(k) is not None}

    # ---- one function: its own parameters
    def signature(fid: str) -> list[tuple]:
        """(name, scope, annotation, default, is a model field)"""
        if fid in c.classes:                                       # a dataclass or a model used as a dependency
            return [(n, at, a, d, True) for n, (at, a, d, _) in fields(fid).items()] if family(fid) == "model" else []
        if fid not in c.written:
            return []
        node, scope = c.written[fid]
        a = node.args
        pos = a.posonlyargs + a.args
        pairs = [*zip(pos, [None] * (len(pos) - len(a.defaults)) + a.defaults)]
        static = any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in node.decorator_list)
        if S[scope]["kind"] == "ClassDef" and not static:
            pairs = pairs[1:]
        pairs += [(a.vararg, None)] if a.vararg else []
        pairs += [*zip(a.kwonlyargs, a.kw_defaults)] + ([(a.kwarg, None)] if a.kwarg else [])
        return [(x.arg, scope, x.annotation, d, False) for x, d in pairs]

    def inputs(fid: str, in_path: set[str]) -> list[dict]:
        """What FastAPI reads from the request for one function, in order (analyze_param)."""
        out = []
        for name, scope, annotation, default, from_model in signature(fid):
            if c.deps(scope, annotation, annotation) or c.deps(scope, default, annotation):
                continue
            s, t, _ = plain(scope, annotation)
            kinds = [name_of(*u) for u in union(s, t)]
            if any(k.startswith(("fastapi.", "starlette.")) and (k.rsplit(".", 1)[-1] in _INJECTED or ".responses." in k) for k in kinds):
                continue
            f = field(name, scope, annotation, default)
            if from_model and not f["kind"]:
                f["description"] = None
            kind = "path" if name in in_path or f["in_name"] in in_path else f["kind"]
            if kind is None:
                kind = "file" if is_file(s, t) else "body" if is_data(s, t) else "query"
            f["in"], f["required"] = kind, f["required"] or kind == "path"
            f["model"] = model_in(s, t)
            f["from"] = fid
            if kind in ("query", "header", "cookie", "path") and f["model"]:
                describe(f["model"])                               # Annotated[Filters, Query()]: one parameter per field
                for x in models[f["model"]]["fields"]:
                    if not x.get("computed"):
                        label = x["name"].replace("_", "-") if kind == "header" and f["dashes"] else x["name"]
                        out.append({**x, "name": label, "in": kind, "required": x["required"] and f["required"], "from": fid, "shown": f["shown"]})
                continue
            f["name"] = f["in_name"] or (name.replace("_", "-") if kind == "header" and f["dashes"] else name)
            out.append(f)
        return out

    def form_fields(strict: bool) -> list[dict]:
        """fastapi.security.OAuth2PasswordRequestForm"""
        rows = [("grant_type", "str" if strict else "str | None", strict, None, {"pattern": "^password$"}), ("username", "str", True, None, {}),
                ("password", "str", True, None, {}), ("scope", "str", False, "''", {}), ("client_id", "str | None", False, None, {}),
                ("client_secret", "str | None", False, None, {})]
        return [{"name": n, "type": t, "refs": [], "required": r, "default": d, "description": None, "limits": x, "deprecated": False, "in": "form",
                 "shown": True, "embed": False, "media": None, "model": None, "from": None} for n, t, r, d, x in rows]

    def scheme(scope: str, e: ast.AST, seen: frozenset = frozenset()) -> dict | None:
        """The security scheme a dependency is: an instance of fastapi.security's classes."""
        if isinstance(e, ast.Call):
            n = name_of(scope, e.func)
            base = next((b for b in sorted(kin(n) if n in c.classes else {n}) if b.startswith("fastapi.") and b.rsplit(".", 1)[-1] in _SCHEMES), None)
            if not base:
                return None
            init = c.method(n, "__init__") if n in c.classes else None
            up, given = None, {}                                   # super().__init__(...) in the subclass, and what its parameters are here
            if init in c.written:
                node, at = c.written[init]
                up = next((x for x in ast.walk(node) if isinstance(x, ast.Call) and isinstance(x.func, ast.Attribute) and x.func.attr == "__init__"), None)
                a = node.args
                names = [x.arg for x in (a.posonlyargs + a.args)[1:]]
                given = {k: (at, d) for k, d in zip(names[len(names) - len(a.defaults):], a.defaults)} | \
                    {k.arg: (at, d) for k, d in zip(a.kwonlyargs, a.kw_defaults) if d is not None} | \
                    dict(zip(names, ((scope, x) for x in e.args))) | {k.arg: (scope, k.value) for k in e.keywords if k.arg}

            def follow(sc, x):
                """A name inside __init__: the argument given here, or the local value."""
                if x is None:
                    return None, None
                if isinstance(x, ast.BoolOp):                      # scopes or {}
                    first = follow(sc, x.values[0])
                    return first if not (isinstance(first[1], ast.Constant) and not first[1].value) else follow(sc, x.values[-1])
                if sc == init and isinstance(x, ast.Name):
                    if x.id in given:
                        return given[x.id]
                    local = same.get(resolve(sc, x), [])
                    if len(local) == 1:
                        return follow(*local[0])
                return sc, x

            def arg(name):
                return follow(init, _kw(up, name)) if up is not None else (scope, _kw(e, name))

            def said(name):
                sc, x = arg(name)
                return read(sc, x) if x is not None else None

            kind, how = _SCHEMES[base.rsplit(".", 1)[-1]]
            out = {"name": said("scheme_name") or (S[n]["name"] if n in c.classes else n.rsplit(".", 1)[-1]), "type": kind, "how": how, "description": said("description")}
            for k in ("name", "tokenUrl", "authorizationUrl", "refreshUrl", "openIdConnectUrl", "bearerFormat", "scopes"):
                if (v := said(k)) is not None:
                    out["key" if k == "name" else "offers" if k == "scopes" else k] = v
            if kind == "oauth2" and how == "password" and "tokenUrl" not in out:
                first = follow(init, up.args[0]) if up is not None and up.args else (scope, e.args[0]) if up is None and e.args else None
                if first:
                    out["tokenUrl"] = read(*first)

            def entries(sc, x):
                """{"password": ...} or OAuthFlows(password=...)"""
                sc, x = follow(sc, x)
                if isinstance(x, ast.Dict):
                    return [(k.value, sc, v) for k, v in zip(x.keys, x.values) if isinstance(k, ast.Constant)]
                return [(k.arg, sc, k.value) for k in x.keywords if k.arg] if isinstance(x, ast.Call) else []
            if kind == "oauth2" and not how:
                flows = entries(*arg("flows"))
                out["how"] = ", ".join(str(f) for f, _, _ in flows)
                for _, sc, x in flows:
                    for k, sc2, v in entries(sc, x):
                        if k in ("tokenUrl", "authorizationUrl", "refreshUrl", "scopes"):
                            out["offers" if k == "scopes" else k] = read(*follow(sc2, v))
            return out
        if isinstance(e, (ast.Name, ast.Attribute)):
            key = resolve(scope, e)
            given = same.get(key, [])
            if len(given) == 1 and key not in seen:
                return scheme(*given[0], seen | {key})
        return None

    # ---- the route
    def response_class(layers: list, scope: str, call: ast.Call) -> tuple[str, str | None, bool]:
        """(class name, media type, is it FastAPI's default): the route's, else the closest router's."""
        for sc, e in [(scope, _kw(call, "response_class")), *((s, _kw(x, "default_response_class")) for s, x in reversed(layers))]:
            if e is None:
                continue
            n = name_of(sc, e)
            known = kin(n) if n in c.classes else {n}
            last = next((x for b in known if (x := b.rsplit(".", 1)[-1]) in _MEDIA), "")
            media = _MEDIA.get(last)
            for name, v in members(n) if n in c.classes else []:
                if name == "media_type":
                    media = read(n, v)
            redirect = any(b.endswith("RedirectResponse") for b in known)
            return ("RedirectResponse" if redirect else "JSONResponse" if last.endswith("JSONResponse") else last or n.rsplit(".", 1)[-1]), media, False
        return "JSONResponse", "application/json", True

    def streams(fid: str | None) -> bool:
        """The handler yields."""
        todo = list(c.written[fid][0].body) if fid in c.written else []
        while todo:
            n = todo.pop()
            if isinstance(n, (ast.Yield, ast.YieldFrom)):
                return True
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                todo.extend(ast.iter_child_nodes(n))
        return False

    def operation(method: str, full_path: str, layers: list, scope: str, call: ast.Call, handler: str | None, found: list[dict]) -> dict:
        """layers: the calls that created or included the routers, from the app down to the route's own router."""
        node = c.written[handler][0] if handler in c.written else None
        in_path = set(re.findall(r"{(\w+)(?::\w+)?}", full_path))
        every = [*layers, (scope, call)]

        # parameters, body and security: the handler, then its dependencies, depth first
        got, security, seen = [], {}, set()

        def visit(fid: str | None, deps: list[dict], scopes: list[str]) -> None:
            if fid:
                if (fid, *scopes) in seen:                         # the same dependency asked with other scopes is visited again
                    return
                if fid not in seen:
                    got.extend(inputs(fid, in_path))
                seen.update((fid, (fid, *scopes)))
            for d in deps:
                asked = list(dict.fromkeys([*scopes, *d["scopes"]]))
                if d["scheme"]:
                    s = security.setdefault(d["scheme"]["name"], {**d["scheme"], "scopes": []})
                    s["scopes"] = list(dict.fromkeys([*s["scopes"], *asked]))
                if d["library"].startswith("fastapi.security.") and d["library"].rsplit(".", 1)[-1].startswith("OAuth2PasswordRequestForm"):
                    if d["library"] not in seen:
                        seen.add(d["library"])
                        got.extend(form_fields(d["library"].endswith("Strict")))
                for x in d["ids"]:
                    visit(x, c.param_deps(x), asked)
        visit(handler, found, [])

        params: dict[tuple, dict] = {}
        order = ["path", "query", "header", "cookie"]
        for must in (False, True):                                 # the required version of a repeated parameter wins
            for f in sorted((f for f in got if f["in"] in order and f["shown"]), key=lambda f: order.index(f["in"])):
                if f["required"] or not must:
                    params[(f["in"], f["name"])] = {**_public(f), "in": f["in"], "from": f["from"] if f["from"] != handler else None}

        sent = list({f["name"]: f for f in reversed([f for f in got if f["in"] in ("body", "form", "file")])}.values())[::-1]
        body = None
        if sent and method not in ("OPTIONS", "TRACE", "WEBSOCKET"):
            kinds = {f["in"] for f in sent}
            one = sent[0]
            embed = len(sent) > 1 or one["embed"] or (one["in"] != "body" and not one["model"])
            media = {f["media"] for f in sent if f["media"]}
            kind = "multipart/form-data" if "file" in kinds or "multipart/form-data" in media and "form" in kinds else \
                next(iter(media)) if len(media) == 1 and all(f["media"] for f in sent) else \
                "application/x-www-form-urlencoded" if "form" in kinds else "application/json"
            body = {"media_type": kind, "required": any(f["required"] for f in sent), "description": None if embed else one["description"]}
            if embed and any(f["model"] for f in sent if f["in"] == "form"):      # a form model next to other form fields: one flat form
                flat = []
                for f in sent:
                    if f["in"] == "form" and f["model"]:
                        describe(f["model"])
                        flat += [{**x, "from": f["from"]} for x in models[f["model"]]["fields"] if not x.get("computed")]
                    else:
                        flat.append(f)
                sent = flat
            if embed:
                body |= {"type": "", "refs": [], "fields": [{**_public(f), "from": f["from"] if f["from"] != handler else None} for f in sent]}
            else:
                body |= {"type": one["type"], "refs": one["refs"], "fields": None, "examples": one.get("examples")}

        responses: dict[str, dict] = {}
        if method != "WEBSOCKET":
            cls, media, is_default = response_class(layers, scope, call)
            status = read(scope, _kw(call, "status_code"))
            if status is None:
                status = 307 if cls == "RedirectResponse" else 200
            main = {"description": read(scope, _kw(call, "response_description"), "Successful Response"), "media_type": None, "type": "", "refs": []}
            stated, rs, yields = _kw(call, "response_model"), scope, streams(handler)
            if stated is None and node is not None and node.returns is not None:
                stated, rs = node.returns, c.written[handler][1]
                names = [name_of(*u) for u in union(rs, stated)]
                if any(n.startswith(("fastapi.", "starlette.")) and n.endswith("Response") or n in c.classes and any(k.endswith("Response") for k in kin(n)) for n in names):
                    stated = None
            s, t, _ = plain(rs, stated)
            if yields and t is not None and isinstance(t, ast.Subscript) and name_of(s, t).rsplit(".", 1)[-1] in _STREAMS:
                t = t.slice.elts[0] if isinstance(t.slice, ast.Tuple) else t.slice
            if isinstance(t, ast.Constant) and t.value is None:
                t = None
            if not (isinstance(status, int) and (status < 200 or status in _NO_BODY)):
                main["media_type"] = "application/jsonl" if yields and is_default else media
                if cls == "JSONResponse" or cls == "EventSourceResponse" and yields:
                    main |= type_of(s, t)
                elif media:
                    main["type"] = "str"
            responses[str(status)] = main
            more: dict = {}
            for sc, x in every:
                more.update(answers(sc, _kw(x, "responses")))
            for code, r in more.items():
                key = code.upper() if code.upper() != "DEFAULT" else "default"
                old = responses.get(key, {})
                text = r.pop("description") or old.get("description") or _RANGES.get(code.upper()) or \
                    (http.client.responses.get(int(code)) if code.isdigit() else None) or "Additional Response"
                kinds = [*(old.get("media_type") or "").split(", "), *(r["media_type"] or "").split(", "), (media or "application/json") if r["type"] else ""]
                responses[key] = {"type": "", "refs": [], **old, **{k: v for k, v in r.items() if v}, "description": text,
                                  "media_type": ", ".join(dict.fromkeys(k for k in kinds if k)) or None}
            if got and not {"422", "4XX", "default"} & set(responses):
                responses["422"] = {"description": "Validation Error", "media_type": "application/json", "type": "HTTPValidationError", "refs": [], "auto": True}

        name = read(scope, _kw(call, "name")) or (node.name if node else "")
        doc = read(scope, _kw(call, "description")) or (inspect.cleandoc(ast.get_docstring(node, clean=False) or "") if node else "")
        custom = any(_kw(x, "generate_unique_id_function") is not None for _, x in every)
        shape = re.sub(r"{(\w+):\w+}", r"{\1}", full_path)
        tags = []
        for sc, x in every:
            t = read(sc, _kw(x, "tags"), [])
            tags += [str(v) for v in t] if isinstance(t, list) else [t]
        extra = read(scope, _kw(call, "openapi_extra"))
        if isinstance(extra, dict) and isinstance(extra.get("tags"), list):
            tags += [str(v) for v in extra["tags"]]
        return {
            "tags": tags,
            "summary": read(scope, _kw(call, "summary")) or name.replace("_", " ").title(),
            "description": str(doc).split("\f")[0].strip(),
            "operation_id": read(scope, _kw(call, "operation_id")) or (None if custom else re.sub(r"\W", "_", f"{name}{shape}") + f"_{method.lower()}"),
            "deprecated": any(read(sc, _kw(x, "deprecated")) is True for sc, x in every),
            "in_schema": method != "WEBSOCKET" and all(read(sc, _kw(x, "include_in_schema")) is not False for sc, x in every),
            "parameters": list(params.values()), "body": body, "security": list(security.values()),
            "responses": [{"status": k, **v} for k, v in responses.items()],
            "extra": extra,
        }

    def answers(scope: str, e: ast.AST | None, seen: frozenset = frozenset()) -> dict[str, dict]:
        """responses={404: {"model": Error, "description": "..."}}, names followed."""
        out: dict[str, dict] = {}
        if isinstance(e, (ast.Name, ast.Attribute)):
            key = resolve(scope, e)
            given = same.get(key, [])
            return answers(*given[0], seen | {key}) if len(given) == 1 and key not in seen else {}
        if isinstance(e, ast.Call):                                # responses=errors(): what the function returns
            f = target(resolve(scope, e.func))
            given = c.returned.get(f, [])
            return answers(f, given[0], seen | {f}) if len(given) == 1 and f not in seen else {}
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.BitOr):
            return {**answers(scope, e.left, seen), **answers(scope, e.right, seen)}
        for k, v in zip(e.keys, e.values) if isinstance(e, ast.Dict) else []:
            if k is None:
                out.update(answers(scope, v, seen))
                continue
            at = scope
            while isinstance(v, (ast.Name, ast.Attribute)) and len(given := same.get(resolve(at, v), [])) == 1 and given[0][1] is not v:
                at, v = given[0]
            parts = {x.value: y for x, y in zip(v.keys, v.values) if isinstance(x, ast.Constant)} if isinstance(v, ast.Dict) else {}
            content = parts.get("content")
            kinds = [str(read(at, x)) for x in content.keys if x is not None] if isinstance(content, ast.Dict) else []
            out[str(read(scope, k))] = {"description": read(at, parts.get("description")), "media_type": ", ".join(kinds) or None,
                                        **(type_of(at, parts["model"]) if "model" in parts else {"type": "", "refs": []})}
        return out

    def about(scope: str, call: ast.Call) -> dict:
        """The top of the Swagger page."""
        out = {"title": read(scope, _kw(call, "title"), "FastAPI"), "version": read(scope, _kw(call, "version"), "0.1.0")}
        for k in ("summary", "description", "terms_of_service", "contact", "license_info", "servers", "openapi_tags", "root_path", "docs_url", "openapi_url"):
            if (e := _kw(call, k)) is not None:
                out[k] = read(scope, e)
        return out

    return SimpleNamespace(value=value, read=read, operation=operation, scheme=scheme, about=about, name_of=name_of, models=models)
