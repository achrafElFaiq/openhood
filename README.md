# codebase-analyser

Graph of a Python codebase: every object written in the code and the relations between them, without running it.

## Run

```bash
uv venv --python 3.12 && uv pip install -e .
.venv/bin/python -m analyser /path/to/repo            # analyse + open the interface on http://127.0.0.1:8770
.venv/bin/python -m analyser /path/to/repo --run "python main.py" --run "uvicorn app.api:app" --run pytest
.venv/bin/python -m analyser /path/to/repo --no-serve --out graph.json
```

The repository's own interpreter (`.venv`, `venv` or `env` inside it, or `--python`) is used to follow imports
into its installed libraries. Nothing from the repository is imported or executed.

## How

- **Extraction**: Python's `ast` reads every `.py` file (virtual environments, `node_modules`, hidden folders skipped).
- **Resolution**: [Jedi](https://github.com/davidhalter/jedi) (MIT) resolves every name the code refers to:
  imports, assignments, `self.` attributes, return types, across files and into the libraries.

## Output (`graph.json`)

| Field | Content |
|---|---|
| `nodes` | `module`, `class`, `function`, `method`, `variable` (module level), `attribute` (class / `self.`), `external` (library object, with `package`, `type`, `stdlib`) — each with `file`, `line`, `end_line`, `doc`, `signature`, `value` as written |
| `edges` | `contains`, `imports`, `inherits`, `decorated_by`, `calls`, `instantiates`, `instance_of`, `assigned_from`, `uses` — each with `count` and call `sites` (`file`, `line`, `args` as written) |
| `unresolved` | references Jedi could not resolve (e.g. methods called on untyped values) |
| `errors` | files that could not be parsed |

## Interface

- **Explorer**: folders → modules → classes / functions / variables; Libraries tab grouped by package; search.
- **Focus graph**: the selected object in the centre, incoming relations on the left, outgoing on the right.
- **Details**: definition, docstring, every relation with its call sites and arguments, source code.
- **Standard library** toggle hides / shows objects from Python's standard library.
