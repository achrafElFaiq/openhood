# swapi

Swagger for FastAPI that shows your code run: every route, the functions it calls, and each step of a request.

## In an app

```python
from fastapi import FastAPI
from swapi import swapi

app = FastAPI()
swapi(app)      # dashboard on http://127.0.0.1:8770 while the app runs
```

Python 3.12 or later. Options: `port`, `host`, `root` (the project's folder, found from the file that calls it), `enabled`, `save`.
`SWAPI=0` in the environment turns it off. It is also off under pytest. If the port is taken, the next free one is used.

Every call of one of the project's routes, from the dashboard or from any client, is saved as a run: input, output, errors, external calls, functions,
and what it showed for the first time. Runs are kept in a SQLite file of the user's own folder (`SWAPI_DATA` changes it), never in the project. Its path is at the
bottom of the Runs page. Real values are saved; those of secret names (`password`, `api_key`, ...) and recognisable keys are replaced by `•••`, but a secret
written as plain text cannot be recognised. `swapi(app, save=False)` saves nothing. The tables are in `swapi/store.sql`.

- **Run** sends a real request through the app: middleware, dependencies, database and paid APIs included.
- The graph shows the path while it runs. Each function shows what it received, what it returned or raised, its time and the lines that ran.
- Only the project's own functions are recorded, and only during a run started from the dashboard. The last 20 runs stay in memory.
- Values named like a password, a token or a key are hidden. Other values are shown as they are: keep the dashboard on your machine.
- Not covered yet: running a WebSocket route.

## Without starting the app

```bash
uv venv --python 3.12 && uv pip install -e .
.venv/bin/python -m swapi /path/to/repo            # analyse + open the interface on http://127.0.0.1:8770
.venv/bin/python -m swapi /path/to/repo --no-serve --out graph.json
```

The project must contain a FastAPI app with routes. The repository's own interpreter (`.venv`, `venv` or `env` inside it, or `--python`)
is used to follow imports into its installed libraries. In this mode nothing from the repository is imported or executed.

## How

- **Extraction**: Python's `ast` reads every `.py` file (virtual environments, `node_modules`, hidden folders skipped).
- **Resolution**: [Jedi](https://github.com/davidhalter/jedi) (MIT) resolves every name the code refers to:
  imports, assignments, `self.` attributes, return types, across files and into the libraries.

- **Routes**: apps and routers are found at module level, inside functions such as `create_app()`, on `self`, and when passed to
  another function. Apps in test files are ignored.

## Output (`graph.json`)

| Field | Content |
|---|---|
| `nodes` | `module`, `class`, `function`, `method`, `variable` (module level), `attribute` (class / `self.`), `external` (library object, with `package`, `type`, `stdlib`) — each with `file`, `line`, `end_line`, `doc`, `signature`, `value` as written |
| `edges` | `contains`, `imports`, `inherits`, `decorated_by`, `calls`, `instantiates`, `instance_of`, `assigned_from`, `uses` — each with `count` and call `sites` (`file`, `line`, `args` as written) |
| `unresolved` | references Jedi could not resolve (e.g. methods called on untyped values) |
| `errors` | files that could not be parsed |

## Interface

- **Overview**: routes, lines, functions and files, then every route with its handler and dependencies.
- **API**: every route laid out as in Swagger, from the app's `openapi.json`: parameters, request body, responses, schemas. Running one draws what the app really did, one card for each function, numbered in the order they ran. Nothing in this graph comes from reading the code. **‹** goes back to the route. The Runs page shows the same graph.
- **Map**: one for each route: what all its runs showed, added together.
- **Inventory**: every function, class and variable with its facts and its code. Test files are hidden until the Tests filter is on.
