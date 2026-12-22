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
| Which functions are recorded, who called whom | `recording/recorder.py` |
| Outside calls | `recording/network.py` |
| How values are shown, hidden secrets | `recording/values.py` |
| The one-word label of an input or output | `recording/label.py` |
| Database tables | `storage/schema.sql` |
| Which files are the project's | `project.py` |
| Saving a run | `storage/store.py`, `storage/save.py` |
| Functions, their versions and their code | `storage/source.py` |
| What the annotations say, for "New" | `storage/declared.py` |
| What the pages ask the database | `storage/reading.py` |
| Dashboard addresses (`/api/...`) | `dashboard/server.py` |
| The pages: Overview, API, Map, Runs, Compare | `dashboard/static/page.js`, one section per page |
| Colours, sizes, layout | `dashboard/static/style.css` |
| Routes of the running app | `frameworks/served.py` |

`analysis/`, `frameworks/fastapi.py` and `frameworks/swagger.py` read the project's code at start. They will be removed (issue #4): do not build on them.

Outside the package: `documentation/` is the documentation site, `docs/example/` a small app to try a change on, `tests/` the tests.

## Before changing anything

- Follow `CONTRIBUTING.md`, step by step with `.claude/skills/update-openhood/SKILL.md`.
- Ask the maintainer before pushing, merging, or creating or closing an issue. Never publish on PyPI.
- No line in commits or pull requests that credits an AI tool.
- Do only what the issue says. Report anything else you find, without fixing it.
