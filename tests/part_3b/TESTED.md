# What is tested

`python run.py` (`--set NAME`, `--only TEXT`, `--list`, `--times`). The rules are in [SPEC.md](SPEC.md); the story number is in the name of each test.

| Set | Project | Checks |
|---|---|---|
| [round_trip](test_round_trip.py) | [01_shapes](projects/01_shapes/app.py) | 15 shapes of requests, WebSocket, client that leaves, late failures: live = saved = after two restarts = what the app wrote down; order, pages |
| [rush](test_rush.py) | [02_rush](projects/02_rush/app.py) | thousands of requests of 2, 25 and 1,000 functions: all listed, once, whole; one bad request among good ones |
| [stop](test_stop.py) | [02_rush](projects/02_rush/app.py) | SIGTERM and SIGINT just after requests, in a stream, with many waiting; what could not be written is counted and said (its duration is not checked) |
| [kill](test_kill.py) | [02_rush](projects/02_rush/app.py) | kill -9 when idle, in a rush, during the start, the first start and the stop: nothing partial or twice, and what was listed is there |
| [workers](test_workers.py) | [02_rush](projects/02_rush/app.py) | 3 or 4 workers, two processes, a killed worker, Ctrl+C: one list |
| [projects](test_projects.py) | [03_two_apps](projects/03_two_apps/app.py), [04_same_name](projects/04_same_name) | requests of two projects or two apps are not mixed |
| [months](test_months.py) | [05_months](projects/05_months/app.py) | the last 10,000 are kept, ids, the Map; more than 10,000 waiting |
| [trouble](test_trouble.py) | [06_trouble](projects/06_trouble/app.py) | read-only, damaged, deleted, locked, full disk: the app answers, `failed` says why, saving goes on |
| [trouble_again](test_trouble_again.py) | 02_rush, 03_two_apps, 06_trouble | troubles that come and go, begin in a rush or last until the stop: nothing lost or twice, exact count, damaged files kept, very large requests dropped and counted |
| [together](test_together.py) | 02_rush, 05_months, 06_trouble, 09_older | processes that start, update, cross the limit or are killed together |
| [code_changed](test_code_changed.py) | [11_changed](projects/11_changed), [12_same_names](projects/12_same_names/app.py) | old requests after the code changed; functions of one file with the same name |
| [strange](test_strange.py) | [07_strange](projects/07_strange/app.py) | broken Unicode, huge numbers, status codes, large bodies, deep recursion, lying content types |
| [strange_again](test_strange_again.py) | 01_shapes, 07_strange, 10_started_twice | unusual requests side by side in one group and during a trouble; repeated query names; the same process started again after a trouble |
| [secrets](test_secrets.py) | [08_secrets](projects/08_secrets/app.py) | 19 ways to send a secret; files searched as bytes in a rush, after a kill, after a stop |
| [update](test_update.py) | [09_older](projects/09_older/app.py) | requests saved by 0.2.0 ([fixture](fixtures/older): that version ran the project and got 5 requests), also with 3 workers and kills |
| [started_twice](test_started_twice.py) | [10_started_twice](projects/10_started_twice) | TestClient and uvicorn.Server three times in one process, with and without lifespan |
| [unchanged](test_unchanged.py) | 01_shapes, 07_strange | same answers and exit code with and without OpenHood, also in trouble |
| [checkers](test_checkers.py) | none | the comparisons see missing, repeated, changed and partial requests |
