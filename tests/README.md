# Tests

openhood is tested from the outside: each set starts real apps, sends requests, and compares the dashboard with what really happened.
Results and every bug found: `docs/testing.md`.

| Set | What it covers | Run |
|---|---|---|
| `blackbox/*.py`, `lifecycle/`, `browser/` | recording, concurrency, start and stop, the page | `python t_core.py`, ... |
| `blackbox/ai_libraries` | OpenAI, Anthropic, LangChain, LangGraph against a fake LLM | `./run.sh NAME` |
| `blackbox/databases` | SQLAlchemy, database drivers, Redis | `./run.sh NAME` |
| `blackbox/servers` | uvicorn, gunicorn, workers, reload, crashes, streams | `./run.sh NAME` |
| `blackbox/dashboard` | every page in a browser, window sizes, large graphs | `./run.sh NAME` |
| `blackbox/real_backends` | two open projects, unchanged; `REPOS` is the folder that holds them | `./run.sh NAME` |
| `blackbox/slowdown` | time and memory added to the app; alone on the machine | `./run.sh NAME` |
| `score_projects.py`, `compare_openapi.py` | what is read from the code of `test_projects/` | `python score_projects.py` |

`cd tests/blackbox && OPENHOOD_VENV=/path/to/venv ./run.sh databases servers`: the environment is a Python 3.12 one with openhood and the libraries of the set.
Each set runs on a copy outside the repository, because openhood takes the repository an app is in as its project. Counts go to `results/`.
`OPENHOOD_PY` is the Python of the older sets (`t_*.py`, `lifecycle/`, `browser/`).
