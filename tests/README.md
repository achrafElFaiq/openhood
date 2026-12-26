# Tests

openhood is tested from the outside: each set starts real apps, sends requests, and compares the dashboard with what really happened.
Results and every bug found: `docs/testing.md`.

| Folder | What it covers |
|---|---|
| [`part_2/`](part_2/TESTED.md) | the watcher: every request is caught once, and the app is not changed |
| [`part_3a/`](part_3a/TESTED.md) | the recorder: every function is in the graph of its request, under the right caller |
| [`part_3b/`](part_3b/TESTED.md) | saving: every request that ended is kept, as it was recorded |
| [`part_3c/`](part_3c/TESTED.md) | the dashboard: each page shows what the app did, and every button does what it says |
| [`ci/`](ci/1_read_app_info.md) | what GitHub tests, one short page per block |
| [`part_1/`](part_1/TESTED.md) | setup and reading the app: 88 projects with known answers, and the setup tests |
| `init/` | functions, their code and the Map; to sort into the next parts |
| `blackbox/` | the older sets, below |

## Part 1

GitHub runs it on each pull request: `projects.yml`, `setup.yml`, `pages.yml`, `requests.yml`, `functions.yml`, `saving.yml` and `dashboard.yml` in `.github/workflows/`. To run it here, with [uv](https://docs.astral.sh/uv/):

```bash
uv sync --no-editable --group tests                    # the exact versions of uv.lock; again after each change in openhood/
source .venv/bin/activate
python tests/part_1/run_projects.py          # the 88 projects; add names to run some of them
pytest tests/part_1/setup                    # not `python -m pytest`: it would import from the repository's folder
node tests/part_1/page_check.cjs             # 14 projects in a browser; first, in tests/part_1: npm ci && npx playwright install chromium
python tests/part_2/run.py                  # every request is caught; --list gives the names, --only runs some of them
python tests/part_3a/run.py                 # every function is recorded; same options
python tests/part_3b/run.py                 # every request is saved; same options
pytest tests/part_3c                         # the pages; first: uv sync --no-editable --group tests --group browser && playwright install chromium
python tests/part_1/check_runner.py          # proves that run_projects.py can fail
python tests/part_1/check_labels.py          # compares the answers of 01 to 50 with FastAPI; needs the libraries of the projects
```

## Older sets

| Set | What it covers | Run |
|---|---|---|
| `blackbox/*.py`, `lifecycle/`, `browser/` | recording, concurrency, start and stop, the page | `python t_core.py`, ... |
| `blackbox/ai_libraries` | OpenAI, Anthropic, LangChain, LangGraph against a fake LLM | `./run.sh NAME` |
| `blackbox/databases` | SQLAlchemy, database drivers, Redis | `./run.sh NAME` |
| `blackbox/servers` | uvicorn, gunicorn, workers, reload, crashes, streams | `./run.sh NAME` |
| `blackbox/dashboard` | every page in a browser, window sizes, large graphs | `./run.sh NAME` |
| `blackbox/real_backends` | two open projects, unchanged; `REPOS` is the folder that holds them | `./run.sh NAME` |
| `blackbox/slowdown` | time and memory added to the app; alone on the machine | `./run.sh NAME` |

`cd tests/blackbox && OPENHOOD_VENV=/path/to/venv ./run.sh databases servers`: the environment is a Python 3.12 one with openhood and the libraries of the set.
Each set runs on a copy outside the repository, because openhood takes the repository an app is in as its project. Counts go to `results/`.
`OPENHOOD_PY` is the Python of the older sets (`t_*.py`, `lifecycle/`, `browser/`).
