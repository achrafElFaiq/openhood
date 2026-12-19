# Progress

## v0.1

- `ast` extraction of modules, classes, functions, methods, module / class / `self.` variables, imports, decorators, calls.
- Jedi resolution of every reference (goto, then infer), mapped back to the project's objects by file + line + name;
  library objects become `external` nodes with their full name.
- Relations: contains, imports, inherits, decorated_by, calls, instantiates, instance_of, assigned_from, uses.
- Interface in the same style as the LangGraph security scanner: explorer, focus graph, details panel, light / dark.

## v0.2 — call graph and coverage

- One call graph for the whole codebase: entry point → function → function; library calls end a path.
- Links: calls, instantiates (→ `__init__`), functions passed as arguments, functions returned, overrides (base → subclass, library base → method).
- Every `def` / `async def` is extracted: checked against an independent `ast` count (`stats.functions`), duplicate names (setters, `@overload`, if/else defs) keep their own node (`name@line`).
- Entry points: `__main__` scripts, module-level code, third-party decorators (routes, fixtures, tools), `test_*` in test files.
- Coverage: functions reachable from the entry points, overall and per file (`stats.coverage`, `node.reached`, `node.entry`).

## v0.3 — commands as starting points

- `--run "<command>"` (repeatable): the commands that run the project are the only starting points.
  Understood: `python file.py`, `python -m mod`, `pytest [paths]`, `uvicorn/gunicorn/hypercorn mod:app`, `streamlit run`, `fastapi run`,
  `flask --app`, `celery -A`, `langgraph dev` (langgraph.json), console scripts of pyproject; `uv run` / `poetry run` prefixes.
- Without `--run`: the commands the project declares (pyproject scripts, langgraph.json, Procfile, Dockerfile ENTRYPOINT + CMD per stage),
  else its `__main__` scripts.
- What runs: a loaded module runs its top-level code, its packages' `__init__` and the modules it imports; `if __name__ == "__main__"`
  is its own node, run only when the file is the command's script; third-party decorators register functions of loaded modules;
  pytest collects the tests of the test files.
- Output: `runs` (command, starts, reached, error), `call_graph.links` (the links followed), `node.reached`, `node.runs`.
- Graph: Codebase → one node per command → its starting points → what runs.

## v0.4 — code explorer

- Left: folders → files → `<module>`, `if __name__ == "__main__"`, classes (class body) → methods, functions → nested functions:
  every line of every file belongs to one item. Badges: callers, calls that could not be resolved.
- Center: the flow of the selected item. "Callers & callees" (depth 1–3) or "Path from the commands" (`--run`).
  Solid = call / instantiation, dashed = handed over / returned / override, amber dashed = call not resolved.
- Right: definition, docstring, relations, source.

## v0.5 — calls made by libraries, overview

- New edges: `registers` (module -> function a library decorator receives, e.g. `@router.get`, `@pytest.fixture`)
  and `implicit` (class -> special method / member of a library base class). Shown dashed in the flow.
- Overview (click the project name): every function no project code calls, grouped as
  registered with a library decorator / called by Python or a library / tests / reached from the command / no caller found.

## v0.6 — entry points

- Overview = where the codebase starts, from the code alone: files no other (non-test) project file imports, or with an
  `if __name__ == "__main__"` block. For each: what starts first (`__main__` calls, top-level calls, functions registered
  with a library decorator in the code it loads), commands the project declares for it, functions reached.
- Test files = one entry, the test suite. Then: entry files where nothing runs, functions reached by no entry.

## Known limits

- Methods called on values Jedi cannot type (untyped dicts, `**kwargs`, results of untyped functions) end up in `unresolved`.
- Objects created from runtime values (strings in config, plugins, `getattr`) are only seen as the call that creates them.
- Coverage is static: reachable by some path in the code, not executed. Methods called on duck-typed objects (test fakes) are not reached.
- Python only.

## v0.7 — hotspots
- Per function: cyclomatic complexity, nesting depth, parameter count (`analysis/metrics.py`).
- `metrics.py`: fan-in / fan-out (distinct callers, tests left out), betweenness (Brandes) on the call graph,
  git history (commits per file, last 90 days, authors, files changed together).
- Score = importance (callers, betweenness, commits) × difficulty (complexity, lines, nesting), each a percentile; 0–100.
  Test functions and leaf helpers (complexity 1, no project calls) are not ranked.
- Dashboard: landing page with nav (Overview / Explore), KPI cards, hotspots table, change-together card, entry-point pills.

## v0.8 — calls through a library (black box)
- `core._through_library`: a project function handed to a library method on a project object, an object made from it
  (`compiled_graph = graph.compile()`), and code calling a library method on it -> node `lib:<object>` (kind `library`),
  edges `into_library` (caller -> box, with the methods called) and `library_runs` (box -> function, dashed, no order).
- The code that hands the functions over is setup, not a run: it gets no `into_library` edge.
