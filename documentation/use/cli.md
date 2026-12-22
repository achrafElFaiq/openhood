# Without starting the app

The `openhood` command opens the dashboard for a project without running it. It reads the routes and the code only, so you get the API documentation but no runs.

Run:

```bash
openhood /path/to/project
```

Nothing from the project is imported or run.

| Option | Effect |
|---|---|
| `--out graph.json` | Write what was read to a JSON file. |
| `--no-serve` | Only write the file. |
| `--python PATH` | The project's Python, to follow its installed libraries. By default `.venv`, `venv` or `env` inside the project. |
| `--port`, `--host` | Where to serve the dashboard. |
| `--open` | Open the browser. |

The project must contain a FastAPI app with routes.
