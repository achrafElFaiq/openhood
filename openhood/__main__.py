"""python -m openhood PATH  —  map of a FastAPI backend: its routes and everything they run, served on localhost."""

import argparse
import json
import sys
from pathlib import Path

from .analysis.graph import analyse
from .analysis.facts import build as build_facts
from .frameworks.fastapi import routes
from .analysis.model import build
from .dashboard.server import serve


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m openhood", description=__doc__)
    p.add_argument("path", help="root folder of the codebase")
    p.add_argument("--python", help="the codebase's Python interpreter (default: PATH/.venv, venv or env if present)")
    p.add_argument("--out", help="write the graph JSON to this file")
    p.add_argument("--dump", help=argparse.SUPPRESS)      # everything the interface needs, for a live app
    p.add_argument("--no-serve", action="store_true", help="only write the JSON")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8770)
    p.add_argument("--open", action="store_true", help="open the browser")
    a = p.parse_args()
    if not Path(a.path).is_dir():
        sys.exit(f"[openhood] Not a folder: {a.path}")
    model = build(a.path)
    api = routes(Path(a.path).resolve(), model)
    if a.dump:
        graph = analyse(a.path, python=a.python)
        Path(a.dump).write_text(json.dumps({"graph": graph, "model": model, "api": api, "facts": build_facts(Path(a.path).resolve(), model, graph)}, default=str))
        return
    apps = [o for o in api["routers"] if o["kind"] == "app"]
    if not apps:
        sys.exit(f"[openhood] No FastAPI app found in {a.path}")
    if not api["routes"]:
        sys.exit("[openhood] FastAPI app found, but no routes: " + ", ".join(f"{o['file']}:{o['line']}" for o in apps))
    graph = analyse(a.path, python=a.python)
    out = Path(a.out) if a.out else Path("graphs") / f"{graph['name']}_{graph['generated_at'].replace(':', '-')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(graph, indent=1, default=str))
    s = graph["stats"]
    print(f"[openhood] {s['files']} files, {sum(s['nodes'].values())} objects, {sum(s['edges'].values())} relations "
          f"in {graph['duration_ms']} ms -> {out}")
    for o in apps:
        print(f"[openhood]   {o['file']}:{o['line']}: {sum(r['app'] == o['id'] for r in api['routes'])} routes")
    if not a.no_serve:
        serve(graph, model, api, a.host, a.port, a.open)


if __name__ == "__main__":
    main()
