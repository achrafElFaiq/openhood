"""Build the requests of a route from its declared path and from the app's own OpenAPI document."""
import json
import re
import uuid
from urllib.parse import quote, unquote, urlencode

PARAMETER = re.compile(r"{(\w+)(?::(\w+))?}")
PATTERNS = {"path": ".*", "int": "[0-9]+", "float": r"[0-9]+(\.[0-9]+)?", "uuid": "[0-9a-fA-F-]{36}"}
NOT_JSON = b"{not json"


def route_accepts(route_path, path):
    """Does this address belong to this declared path? Written from Starlette's documented converters."""
    pattern, end = "", 0
    for found in PARAMETER.finditer(route_path):
        pattern += re.escape(route_path[end:found.start()]) + f"({PATTERNS.get(found[2], '[^/]+')})"
        end = found.end()
    return re.fullmatch(pattern + re.escape(route_path[end:]), path, re.DOTALL) is not None


def value_for(converter, schema, n):
    """A value of a path or query parameter that carries the number n."""
    schema = first_choice(schema)
    kind = schema.get("type")
    if converter == "path":
        return f"folder/{n}"
    if converter == "uuid" or schema.get("format") == "uuid":
        return str(uuid.UUID(int=n))
    if schema.get("enum"):
        return str(schema["enum"][0])
    if converter in ("int", "float") or kind in ("integer", "number"):
        return str(n)
    if kind == "boolean":
        return "true"
    return f"x{n}"


def first_choice(schema):
    return next((s for s in schema.get("anyOf", []) if s.get("type") != "null"), schema)


def fill_path(route_path, schemas, n, valid=True):
    """The address of a route, not yet encoded. Invalid values are texts, where the route's pattern allows them."""

    def value(found):
        name, converter = found.groups()
        if not valid and converter is None:
            return f"not-valid-{n}"
        return value_for(converter, schemas.get(name, {}), n)

    return PARAMETER.sub(value, route_path)


class Document:
    """The app's OpenAPI document; empty when the app has none."""

    def __init__(self, text):
        try:
            self.content = json.loads(text)
            self.content["paths"]
        except (ValueError, KeyError, TypeError):
            self.content = {"paths": {}}

    def operation(self, method, route_path):
        plain = PARAMETER.sub(r"{\1}", route_path)
        return self.content["paths"].get(plain, {}).get(method.lower(), {})

    def follow(self, schema):
        while "$ref" in schema:
            node = self.content
            for key in schema["$ref"].split("/")[1:]:
                node = node[key]
            schema = node
        return schema

    def example(self, schema, n, depth=0):
        """A value that fits a JSON schema."""
        schema = self.follow(schema)
        for key in ("anyOf", "oneOf", "allOf"):
            if schema.get(key):
                return self.example(schema[key][0], n, depth)
        if "const" in schema or schema.get("enum"):
            return schema.get("const", (schema.get("enum") or [None])[0])
        kind = schema.get("type")
        if kind == "object" and depth < 6:
            required = schema.get("required", [])
            return {k: self.example(v, n, depth + 1) for k, v in schema.get("properties", {}).items() if k in required}
        if kind == "array":
            return [self.example(schema.get("items", {}), n, depth + 1)] if depth < 6 else []
        if kind in ("integer", "number"):
            return n
        return {"boolean": True, "null": None, "object": {}}.get(kind, value_for(None, schema, n))

    def body(self, operation, n):
        """(content type, bytes) of a valid body; (None, None) when the route takes none."""
        content = self.follow(operation.get("requestBody", {})).get("content", {})
        if not content:
            return None, None
        kind, described = next(iter(content.items()))
        value = self.example(described.get("schema", {}), n)
        if kind == "application/x-www-form-urlencoded":
            return kind, urlencode(value, doseq=True).encode()
        if kind == "multipart/form-data":
            return "multipart/form-data; boundary=border", multipart(value)
        return kind, json.dumps(value).encode()


def multipart(fields):
    parts = []
    for name, value in fields.items():
        for item in value if isinstance(value, list) else [value]:
            parts.append(f'--border\r\nContent-Disposition: form-data; name="{name}"; filename="{name}.txt"\r\n\r\n{item}\r\n')
    return ("".join(parts) + "--border--\r\n").encode()


def requests_of(route, document, numbers):
    """Three calls: everything valid; no query and no body; wrong values and a broken body."""
    operation = document.operation(route["method"], route["path"])
    parameters = [document.follow(p) for p in operation.get("parameters", [])]
    schemas = {p["name"]: document.follow(p.get("schema", {})) for p in parameters if p["in"] == "path"}
    for valid, bare in ((True, False), (True, True), (False, False)):
        n = next(numbers)
        path = fill_path(route["path"], schemas, n, valid)
        query, headers, body = {"number": n}, {}, None
        if not bare:
            for p in parameters:
                value = value_for(None, document.follow(p.get("schema", {})), n) if valid else "not-valid"
                if p["in"] == "query":
                    query[p["name"]] = value
                elif p["in"] == "header":
                    headers[p["name"]] = value
            kind, body = document.body(operation, n)
            if body is not None:
                headers["Content-Type"] = kind
                body = body if valid else NOT_JSON
        yield path, quote(path, safe="/") + "?" + urlencode(query), headers, body


def decoded(target):
    """The address as SPEC.md describes it: decoded, without the query."""
    return unquote(target.partition("?")[0])
