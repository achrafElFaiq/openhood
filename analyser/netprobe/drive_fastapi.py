"""Calls every route of a FastAPI app once, in-process, with inputs built from its OpenAPI schema.

    python drive_fastapi.py module.path:app [--timeout 60]

The app's own outgoing requests (LLM, DB, HTTP…) are real; the calls into the app are not (TestClient, no socket).
Prints one line per route: method, path, status or error.
"""
import argparse
import importlib
import json
import os
import signal
import sys


def sample(schema: dict, defs: dict, depth: int = 0):
    if depth > 6 or not isinstance(schema, dict):
        return None
    if "$ref" in schema:
        return sample(defs.get(schema["$ref"].split("/")[-1], {}), defs, depth + 1)
    for k in ("example", "default"):
        if k in schema:
            return schema[k]
    if schema.get("examples"):
        ex = schema["examples"]
        return ex[0] if isinstance(ex, list) else next(iter(ex.values()), None)
    if "enum" in schema:
        return schema["enum"][0]
    for k in ("anyOf", "oneOf", "allOf"):
        if k in schema:
            opts = [s for s in schema[k] if s.get("type") != "null"] or schema[k]
            return sample(opts[0], defs, depth + 1)
    t = schema.get("type")
    if t == "object" or "properties" in schema:
        return {k: sample(v, defs, depth + 1) for k, v in schema.get("properties", {}).items()}
    if t == "array":
        return [sample(schema.get("items", {}), defs, depth + 1)]
    return {"string": "What are the obligations for a high-risk AI system?", "integer": 1, "number": 1.0, "boolean": True}.get(t)


class _Timeout(Exception):
    pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("app")
    ap.add_argument("--timeout", type=int, default=60)
    a = ap.parse_args()
    mod, _, attr = a.app.partition(":")
    sys.path.insert(0, os.getcwd())
    app = getattr(importlib.import_module(mod), attr or "app")
    if callable(app) and not hasattr(app, "openapi"):        # an app factory
        app = app()
    from fastapi.testclient import TestClient

    spec = app.openapi()
    defs = spec.get("components", {}).get("schemas", {})

    def on_alarm(*_):
        raise _Timeout()

    signal.signal(signal.SIGALRM, on_alarm)
    with TestClient(app, raise_server_exceptions=False) as client:
        for path, ops in spec.get("paths", {}).items():
            for method, op in ops.items():
                if method not in ("get", "post", "put", "patch", "delete"):
                    continue
                url, params = path, {}
                for p in op.get("parameters", []):
                    v = sample(p.get("schema", {}), defs)
                    if p.get("in") == "path":
                        url = url.replace("{" + p["name"] + "}", str(v if v is not None else 1))
                    elif p.get("in") == "query" and p.get("required"):
                        params[p["name"]] = v
                body = None
                content = op.get("requestBody", {}).get("content", {})
                if "application/json" in content:
                    body = sample(content["application/json"].get("schema", {}), defs)
                signal.alarm(a.timeout)
                try:
                    r = client.request(method.upper(), url, params=params, json=body)
                    _ = r.content
                    print(f"{method.upper():6} {path}  {r.status_code}", flush=True)
                except _Timeout:
                    print(f"{method.upper():6} {path}  timed out", flush=True)
                except Exception as e:
                    print(f"{method.upper():6} {path}  {type(e).__name__}: {str(e)[:120]}", flush=True)
                finally:
                    signal.alarm(0)


if __name__ == "__main__":
    main()
