"""python -m analyser PATH  —  graph of a Python codebase (objects and their relations), served on localhost."""

import argparse
import json
from pathlib import Path

from .core import analyse
from .server import serve


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m analyser", description=__doc__)
    p.add_argument("path", help="root folder of the codebase")
    p.add_argument("--run", action="append", metavar="COMMAND",
                   help='a command that runs the project, e.g. "python main.py", "uvicorn app.main:app", "pytest" (repeatable; '
                        "default: the commands the project declares)")
    p.add_argument("--python", help="the codebase's Python interpreter (default: PATH/.venv, venv or env if present)")
    p.add_argument("--out", help="write the graph JSON to this file")
    p.add_argument("--no-serve", action="store_true", help="only write the JSON")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8770)
    p.add_argument("--open", action="store_true", help="open the browser")
    a = p.parse_args()
    graph = analyse(a.path, python=a.python, run=a.run)
    out = Path(a.out) if a.out else Path("graphs") / f"{graph['name']}_{graph['generated_at'].replace(':', '-')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(graph, indent=1, default=str))
    s = graph["stats"]
    print(f"[codebase-analyser] {s['files']} files, {sum(s['nodes'].values())} objects, {sum(s['edges'].values())} relations "
          f"in {graph['duration_ms']} ms -> {out}")
    for r in graph["runs"]:
        print(f"[codebase-analyser]   {r['command']}: " + (f"error: {r['error']}" if r["error"] and not r["starts"] else f"{r['reached']} functions reached"))
    if not a.no_serve:
        serve(graph, a.host, a.port, a.open)


if __name__ == "__main__":
    main()
