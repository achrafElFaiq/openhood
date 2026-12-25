# OpenHood, for coding agents

A development tool for FastAPI. `openhood(app)` records each request while the app runs, and a local dashboard shows the functions it ran, their values and the outside calls it made. It shows what really ran.

## How it works

1. A request arrives: `app.py` starts a run.
2. `recording/` follows the project's functions, their values and their outside calls.
3. `storage/` writes the finished run in a SQLite file, from a separate thread.
4. `dashboard/` serves the page, which shows the live run and the saved ones.

## Where to work

Paths are in `openhood/`.

| To change | Go to |
|---|---|
| Start, stop, following a request, runs sent from the dashboard | `app.py` |
| Which functions ran, who called whom | `recording/graph.py` |
| What Python tells us, and what we do with it | `recording/recorder.py` |
| Outside calls | `recording/details/connections.py`, then `python_sockets.py`, `c_connections.py`, `readable_exchange.py` |
| Work given to a thread, a task or a queue | `recording/handed_work.py` |
| How values are shown | `recording/details/show_value.py` |
| Hidden secrets | `recording/details/hide_secrets.py`, `found_secrets.py` |
| What a value is made of, for "New" | `recording/details/describe_value.py` |
| The one-word label of an input or output | `storage/kind_of_data.py` |
| Database tables | `storage/schema.sql` |
| Which files are the project's | `project.py` |
| Saving a run | `storage/store.py` (the thread), `fair_copy.py` (what is kept of a run), `save.py` (the rows), `database.py` (the file) |
| Functions, their versions and their code | `storage/source.py` |
| What the annotations say, for "New" | `storage/news.py`, `storage/declared.py` |
| What the pages ask the database | `storage/reading.py` |
| Dashboard addresses (`/api/...`) | `dashboard/server.py` |
| A page | `dashboard/static/js/`: `overview.js`, `routes.js` (API), `map.js`, `runs.js`, `compare.js` |
| The form of a route, and the run it starts | `dashboard/static/js/send.js` |
| What is inside a run, and the panel of a function | `dashboard/static/js/run_details.js`, `function_panel.js`, `value_box.js` |
| The graphs | `dashboard/static/js/live_graph.js` (API), `saved_graph.js` (Runs, Compare), `layered.js` (Map) |
| What several pages share: what is open, words, small pieces | `dashboard/static/js/state.js`, `words.js`, `html.js` |
| Colours, sizes, layout | `dashboard/static/css/`, one file per page |
| The app's name, routes and documentation | `read_app.py` |
| Which route a request is for, what it receives and returns | `frameworks/served.py` |

Outside the package: `documentation/` is the documentation site, `docs/example/` a small app to try a change on, `tests/` the tests.

## Before changing anything

- Follow `CONTRIBUTING.md`, step by step with `.claude/skills/update-openhood/SKILL.md`.
- Ask the maintainer before pushing, merging, or creating or closing an issue. Never publish on PyPI.
- No line in commits or pull requests that credits an AI tool.
- Do only what the issue says. Report anything else you find, without fixing it.
