# Test log

What was tested, what each run gave, what was fixed and how, and what is still open. Every entry has an example taken from a real run.

How to read a result:
- **pass** / **fail**: compared with what must have happened.
- **unspecified**: the documentation does not say what should happen, so it is not counted as a failure.
- **found**: external calls shown on the right run, function, line and address. **wrong**: calls shown on a run that did not make them. It must be 0.

---

## 1. Summary

| Date | Run | Code tested | Result |
|---|---|---|---|
| 2026-12-18 | A1 | before the fixes | 110 pass, 10 fail |
| 2026-12-18 | B1 lifecycle | first fixes in progress | 74 pass, 1 fail, 5 unspecified |
| 2026-12-18 | B1 browser | first fixes in progress | 30 pass, 5 fail, 1 inconclusive |
| 2026-12-19 | A2 | first fixes | 112 pass, 9 fail. One regression |
| 2026-12-19 | A3 | regression fixed | 117 pass, 4 fail |
| 2026-12-19 | A4 | `e85e4d8` | 117 pass, 4 fail (none is a bug, see 5) |
| 2026-12-19 | B2 lifecycle | `e85e4d8` | 78 pass, 0 fail, 5 unspecified |
| 2026-12-19 | B2 browser | `e85e4d8` | 33 pass, 2 fail (none is a bug, see 5), 1 inconclusive |
| 2026-12-19 | C, AI SDKs | `e85e4d8` | 1776 pass, 97 fail, 4 unspecified: 5 causes, see 6 |
| 2026-12-19 | C, databases | `e85e4d8` | 293 pass, 17 fail, 5 unspecified: 3 causes, see 6 |
| 2026-12-19 | C, workers and servers | `e85e4d8` | 179 pass, 6 fail, 14 unspecified: 3 causes, see 6 |
| 2026-12-19 | C, real AI backends | `e85e4d8` | 565 pass, 34 fail, 22 unspecified: 6 causes, see 6 |
| 2026-12-19 | C, dashboard in a browser | `e85e4d8` | 236 pass, 55 fail, 4 unspecified: 16 causes, see 6 |
| 2026-12-19 | A5 | fixes of section 6 (`753ba2f`) | 117 pass, 4 fail (the same 4, see 5). 3,533 of 3,533 external calls found, 0 wrong |
| 2026-12-19 | B3 lifecycle / browser | same | 78 pass, 0 fail / 33 pass, 2 fail (the same 2, see 5), 1 inconclusive |
| 2026-12-19 | C2, AI SDKs | same | **1919 pass, 0 fail**, 2 unspecified |
| 2026-12-19 | C2, databases | same | **311 pass, 0 fail**, 4 unspecified |
| 2026-12-19 | C2, workers and servers | same | **185 pass, 0 fail**, 13 unspecified |
| 2026-12-19 | C2, real AI backends | same | 592 pass, 7 fail (all 6.14, a choice), 22 unspecified |
| 2026-12-19 | C2, dashboard in a browser | same | 287 pass, 4 fail (none is a bug, see 5), 4 unspecified |
| 2026-12-19 | D, slowdown and memory | `753ba2f` | 19 pass, 11 fail, 73 unspecified: 3 causes, see 8 |
| 2026-12-20 | All sets again | reorganised code, see 9 | the same counts as A5, B3 and C2, set by set |

The tests were not changed between runs of the same set.

---

## 2. The test sets

| Set | Written by | What it knew | Where |
|---|---|---|---|
| A | an agent | README and `docs/views`, plus a list of areas to cover. Never openhood's code | `tests/blackbox/t_*.py` |
| B | Astra | not recorded. Its browser checks match the page's wording closely | `tests/blackbox/lifecycle`, `tests/blackbox/browser` |
| C | six agents, one per area | README and `docs/views`, and one line naming the area. Never the code or earlier results | `tests/blackbox/`: `ai_libraries`, `databases`, `servers`, `real_backends`, `dashboard`, `slowdown` |

Run them:

```bash
cd tests/blackbox/lifecycle && python run.py      # ports 19220-19221, needs httpx and websockets
cd tests/blackbox/browser && sh run.sh            # ports 19210-19211, needs node and Playwright
```

Set A still has the paths of the machine it was written on (`harness.py`), and so does `browser/run.cjs`. To fix before anyone else can run them.

---

## 3. What is tested, with an example of each

### Recording (set A)

| Area | Example | Must show |
|---|---|---|
| Parameters | `GET /items/5?q=xx` | input `{"path": {"item_id": "5"}, "query": {"q": "xx"}}` |
| Body | `POST /items` with `{"name": "pen", "price": 2.5}` | that body, labelled `Item` |
| Refused body | `POST /items` with a wrong body | 422, "Validation error", and `create_item` did not run |
| Nested calls | `nested` → `a_level` → `b_level` → `c_level` | four functions numbered 1 to 4, each under its caller |
| Same function several times | `square(1)`, `square(2)`, `square(3)` | three calls: 1, 4, 9 |
| Recursion | `fact(4)` | four calls, each under the one before: 24, 6, 2, 1 |
| Async | `n=5`, waits 10 ms | returned 105, took at least 10 ms |
| Stream | three chunks | the answer is intact, 3 items, labelled "Stream" |
| Values per line | `acc` in a loop | 0, then 10, then 30 |
| Error not handled | `/boom` raises `ValueError` | 500, `ValueError: boom-unhandled`, on the function that raised it |
| Error handled | `/handled` does `int("abc")` in a `try` | 200, the error on line 106, statement `int("abc")` |
| Secrets | `password="hunter2-PLAINPW"` | `•••` in the run, and the text nowhere in the SQLite file |
| HTTP call | `httpx.post(":9150/echo", {"rid": "RID-httpx_sync"})` | `call_httpx_sync`, line 130, `localhost:9150`, what was sent and what came back |
| Call made in C | `conn.query(...)` through libc `send()` | `call_c`, line 183, `localhost:9162`. The content cannot be seen |
| Map | `/nested` | route → nested → a → b → c |
| Overview | `/multi` called 5 times | 5 runs, longest 850 µs, median 640 µs |
| Restart | 306 runs, then the app restarts | the same 306 runs, the next one is 307 |
| Large body | 5 MB of JSON | the app's answer is right, less than 1 MB is saved |
| Load | 300 requests, 30 at once | 300 new runs |
| App unchanged | 16 requests with and without openhood | same status, headers and body |

### FastAPI features (set B, lifecycle)

| Area | Example | Must show |
|---|---|---|
| Nested routers, replaced dependency | `GET /v1/nested/7` | `gate`, `replacement`, `nested`, `release` |
| Refused by a dependency | `GET /auth` → 401 | `gate`, `authenticate`; the route's function did not run |
| Refused by a middleware | `GET /early` → 403 | a run of `GET /early` with `gate` only |
| Error turned into an answer | `GET /fault/again` → 409 | `fault` raised `FixtureFault`, `translate` answered |
| Parallel | two `branch()` at once | the same order number on both |
| After the answer | `GET /queue` | `enqueue`; `later` too (unspecified) |
| WebSocket | `alpha`, `beta` → `ALPHA`, `BETA` | `socket_session`, `echo`, `echo` |
| Form, file | `note=blue sky`, `tiny.txt` | labelled "Form", "File" |

### Dashboard (set B, browser)

| Page | Example | Must show |
|---|---|---|
| API | Run `/pick/{slot}` with no `slot` | "slot is required" |
| API | Run it with `slot=7`, `{"fruit": "plum"}` | 200 and `plum!!`; `decorate()` is one card, "2 ×" |
| API | Run `/slow`, then Stop | Stop goes back to Run; "Stopped" in Runs |
| Map | call the route with curl while the page is open | `alternate()` appears within 4 s |
| Runs | `GET /conflict` → 409 | first in the list within 3 s, under Errors |

### Simultaneous requests (set A)

Requests sent 1, 5 and 20 at a time. Each one uses its own text and port, so a call on the wrong run is recognised.
Example: request 3 sends `C-x-3` to port 9163. If port 9163 shows on request 4, that is one "wrong".

---

## 4. Bugs found and fixed

All in `e85e4d8`. "Found by" is the run that showed it.

### 4.1 Calls credited to the wrong request
- **Found by:** A1.
- **Example:** a background thread sends every few milliseconds while one request runs. Six of the thread's calls showed on requests that never made them.
- **Cause:** calls made by C libraries were found by timing: "which connection sent something during this line?". Anything else sending at that moment was counted.
- **Fix:** the connection is taken from the object the line calls. For `conn.query("x")`, openhood reads how many bytes `conn` has sent before and after the line. Other connections are never looked at.
- **After:** wrong = 0 in every scenario.

### 4.2 Calls made by C libraries missed
- **Found by:** A1.
- **Example:** 20 requests share 3 connections. 3% of the calls were found. Even one at a time, very fast calls were missed: 66 of 200.
- **Cause:** the same timing method. It gave up when several requests ran, and ignored very short lines.
- **Fix:** the same as 4.1.
- **Regression in A2:** `conn.query(...)` was not recorded at all, even alone, because Python reports such a call as the function `query` with `conn` as its first argument, and only the other form was handled. Fixed before A3.

| Found with 1 / 5 / 20 requests at once | A1 | A2 | A3 and A4 |
|---|---|---|---|
| Python networking | 100 / 100 / 100% | 100 / 100 / 100% | 100 / 100 / 100% |
| C, own connection | 100 / 57 / 50% | 50 / 50 / 50% | 100 / 100 / 100% |
| C, 3 shared connections | 100 / 20 / 3% | 0 / 0 / 0% | 100 / 100 / 100% |
| Background thread sending | 100 / 29 / 29% | 100 / 29 / 29% | 100 / 100 / 100% |
| 10 very fast C calls | 100 / 17 / 9% | 9 / 9 / 9% | 100 / 100 / 100% |
| C calls in two threads | 0 / 0 / 0% | 50 / 50 / 50% | 100 / 100 / 100% |
| All routes mixed | 100 / 31 / 26% | 100 / 29 / 35% | 100 / 100 / 100% |

**Limit:** measured with Python's own event loop. With uvloop, calls are missed: see 6.1.

### 4.3 Functions run in a thread missing
- **Found by:** A1.
- **Example:** `/f/par` starts two threads, `par_one` and `par_two`. Only `f_par` showed.
- **Fix:** a thread started during a request belongs to that request's run.
- **After:** `f_par`, `par_one`, `par_two`, with their calls.

### 4.4 First requests lost
- **Found by:** A1.
- **Example:** 14 requests sent right after the start. The 5 sent before openhood had finished reading the code were not saved.
- **Fix:** they are kept, then saved once the code is read. Their functions are not followed.
- **After:** 0 lost of 14.
- **Limit:** if the app stops before the code is read, they are still lost: see 6.9.

### 4.5 The app could not start
- **Found by:** A1.
- **Example:** the dashboard wants port 9117, which is taken. It took 9118, the app's own port, and the app stopped with "address already in use".
- **Fix:** the system gives a free port; its address is printed.
- **After:** dashboard on 65342, app on 9118.

### 4.6 Details missing from a run
- **Found by:** A1.
- **Example 1:** `GET /items/5?q=xx` saved `q` but not `item_id`. Both are saved now.
- **Example 2:** for `int("abc")` in a `try`, the whole `try` block was shown and no line. Now line 106, `int("abc")`.

### 4.7 The page froze on a second Run
- **Found by:** B1 browser, as "Stop does not stop".
- **Example:** run a route, open a function, press Run again. Nothing was sent, "running" stayed forever, and Stop had nothing to stop.
- **Cause:** the closed panel still pointed to its function, which had not run yet in the new run. The page stopped on that error.
- **Fix:** closing a panel forgets its function, and a function that has not run yet is skipped.
- **After:** three runs in a row sent three requests, with no error.

### 4.8 Requests refused early not saved
- **Found by:** B1 lifecycle.
- **Example:** a middleware answers 403 to `GET /early`. No run was saved.
- **Cause:** the request never reached its route, so openhood did not know which route it was for.
- **Fix:** the app's own router is asked. `GET /out/in/8/x` refused → saved as `/out/in/{n:int}/x`, with `n = 8`.
- **Checked on:** FastAPI 0.136.3 and 0.168.0, included routers, a mounted app, and a middleware that gives the app a copy of the request.

### 4.9 WebSocket runs counted as failed
- **Found while** fixing 4.8 (B1 had it as unspecified).
- **Example:** an accepted WebSocket had no status, and the Overview counted it as failed. Now 101 when accepted, 403 when refused. Runs saved before keep no status.

### 4.10 Map: empty route, last calls
- **Found by:** B1 browser.
- **Example 1:** `/unused` was never called and the Map showed its card. Now "No runs."
- **Example 2:** a click on a last call of `decorate()` opened the run, not the call. Now it opens the run's graph on call 2, returned `'apple!extra!'`.

### 4.11 The dashboard disappeared when pytest was only imported
- **Found while** checking a rule added by the first fixes. Never released.
- **Example:** an app that does `import pytest` got no dashboard. The rule took "pytest is loaded" for "tests are running".
- **Fix:** off only when pytest runs: it says so in the environment, or it is among the callers.
- **Checked with pytest 9.2.0:** imported → on; tests running → off; tests running with `OPENHOOD=1` → on.

---

## 5. Checks that still fail and are not bugs

The tests are kept as they were written, so these stay red.

| Check | Example | Why |
|---|---|---|
| Next free port (2 checks) | 9117 is taken, the test looks for the dashboard on 9118 | The next port can be the app's own. When openhood starts, the app's port still looks free and the server does not give its number (measured: port 19341 was free at startup, in use at the first request) |
| `pytest` imported | a stand-in module named `pytest` is imported, the test wants no dashboard | It would bring 4.11 back |
| C calls in threads | condition `False if not any(True for _ in []) else True` | It is always false. The simultaneous requests cover this case: 100% |
| Map panel | expects "Input … Last runs" | The panel was redesigned. `docs/views/map.md` describes the new one |
| Last call | expects the argument `apple` as text | The right call opens. Arguments show on hover, in the code |

**Dashboard, 4 checks** (820 and 390 px, a run open): "10 rows printed over the next one". In a narrow window some columns are hidden. The browser gives a hidden cell the position 0, which the check reads as "below" every row scrolled off the top. Counting only the cells on screen gives 0.

---

## 6. Found by set C, and what was done

The tables under each area show what was found on `e85e4d8`. All of it is fixed except 6.14. Before and after, from the same tests:

| | Fix | Example, before → after |
|---|---|---|
| 6.1 uvloop | the moment a library writes on a uvloop connection is followed, for the request that does it | `GET /reuse` three times: 1, 0, 0 → 1, 1, 1 |
| 6.2 two requests on one line | each request and its reply are kept apart | a redirect: "231 bytes, not text" → both replies readable |
| 6.3 stray byte | the event loop waking itself up is no longer taken for a call | a zero byte, then `POST` → `POST` |
| 6.4 visitor who leaves | the run is marked Stopped | leaves after 4 of 40 items: 200, no mark → "Stopped" |
| 6.5 long replies | kept up to 256,000 characters, as documented | 60,000 characters: cut at 20,000 → whole |
| 6.6 SQLAlchemy | a library's call on a database connection is followed too; the bytes are counted during that call only | `SELECT 7`: nothing → the Postgres address |
| 6.7 opening a connection | the connection a driver's `connect` returns is read (PEP 249) | `psycopg.connect(DSN)`: nothing → the Postgres address |
| 6.8 Redis password | hidden in `AUTH` and `HELLO` | `AUTH default <password>` → `AUTH ••• •••`. In no saved file after the database tests |
| 6.9, 6.10 first seconds | runs are followed and saved from the first one; the code is read afterwards | stopped after 1 s: 0 of 20 → 20 of 20. Runs without functions: 19 of 48 → 0 of 47; with 300 more files, 132 of 189 → 0 of 183 |
| 6.11 project folder | the folder is widened when the app has already imported code next to it, never above the repository | gpt-researcher: 56 → 663 calls |
| 6.12 returned key | once a secret name held a value, the value is hidden in the whole run | `k = get_api_key()`: the key → `•••` |
| 6.13 normal end | the end of an iterator that crossed a function is handled by the one that catches it | not handled → handled by `drain` |
| 6.15 to 6.25 | the page | all pass; see the list below |

**A mistake on the way:** the first version of 6.6 still missed 5 checks of 315. `db.get(Author, 1)` showed nothing, because a cursor seen while it was being made was remembered as having no connection. Fixed, and 0 fail since.

**Limits that stay:**
- A number, a secret under 8 characters, or a plain word under 16 letters (`postgres`) is hidden under its own name only. Hiding it everywhere would hide ordinary text.
- With uvloop the address of a call shows, not its content: uvloop is written in C and does not give it.
- Not covered: a library written in C whose connection Python cannot see, and `asyncpg` with uvloop (not installed here, so not tested).
- Runs saved before these fixes keep what they had, a key in clear included.

### AI SDKs

Real OpenAI, Anthropic, LangChain and LangGraph clients with a local stand-in for the models. The five were reproduced a second time with the tester's own script.

| | Example | Must show | Shows |
|---|---|---|---|
| **6.1 Calls missed with uvloop** (serious) | `GET /reuse` three times; the model received 3 calls | 1, 1, 1 | 1, 0, 0 |
| **6.2 Second reply lost** | one line makes two calls, compressed replies | both replies | the first one |
| **6.3 A stray byte sent** | first `GET /reuse` | starts with `POST` | a zero byte, then `POST` |
| **6.4 Visitor leaves during a stream** | `GET /slow`, leaves after 4 of 40 items | to decide: "Stopped"? | 200, no mark |
| **6.5 Long replies cut** | a reply of 60,000 characters | whole: `api.md` says about 256 KB | cut at 20,000 |

6.1 matters most: uvicorn uses uvloop by default when it is installed, and `fastapi[standard]` and `uvicorn[standard]` install it on macOS and Linux. It happens with one user and one request at a time.

What held in the same run:
- each of 108 requests sent at once had its own run, with the right functions;
- nothing from one request showed in another;
- the app's answers were the same with and without openhood;
- the made-up keys were nowhere in the saved files.

### Databases

A real PostgreSQL 17.9 server; the real `redis` 8.2.1 client with a stand-in server. Reproduced a second time with the tester's own script.

| | Example | Must show | Shows |
|---|---|---|---|
| **6.6 SQLAlchemy queries missed** (serious) | `with eng.connect() as c: return c.execute(text("SELECT 7")).scalar()` | the Postgres address | nothing, in every run |
| **6.1 again, with Redis** | `await r.get("x")` on an open connection, with uvloop | the Redis address | only the call that opens the connection |
| **6.7 Opening a connection missed** | a function that only does `return psycopg.connect(DSN)` | the Postgres address | nothing. `AsyncConnection.connect` shows |
| **6.8 Redis password in clear** (to decide) | a client with a password opens its connection | `•••` | `AUTH default <password>` in "Sent", saved in the SQLite file |

6.6 is not new: the version before the fixes of 4.1 misses the same queries. Calls through the driver itself show: `psycopg`, and the cursor of `eng.raw_connection()`.

What held in the same run:
- 600 mixed calls, 40 at once: every answer right, one run for each, nothing mixed;
- no `psycopg` or sync Redis call lost under load;
- 58 calls gave the same answers, and the servers received the same queries, with and without openhood;
- passwords in an argument or in a Postgres URL are hidden.

### Workers and servers

uvicorn and gunicorn, 1 and 3 workers, reload, crashes, long connections. The failures were reproduced a second time with the tester's own scripts.

| | Example | Must show | Shows |
|---|---|---|---|
| **6.9 Runs lost when the app stops early** (serious) | 20 calls, the app is stopped 1 s after it starts | 20 runs | 0 runs, 3 times out of 3. Stopped after 5 s: 20 |
| **6.10 First runs without their functions** | calls sent from the first instant | every run with its functions | 19 of 48 runs have none. With 300 more files: 132 of 189 |
| **6.4 again** | a visitor leaves during a stream | to decide | 200, no mark |

6.9 and 6.10 have one cause: nothing is written or followed until the code is read. That takes about 2 s for 4 files and about 14 s with 300 more, after every restart.

To decide, nothing is documented:
- the app is killed (SIGKILL) right after 60 calls: the last 44 are lost, the file stays healthy;
- a request that kills its own process leaves no run;
- after `gunicorn` reloads (HUP), the dashboard usually moves to another port, which is printed;
- a WebSocket is listed only when it closes, without its messages;
- two apps in one process: each dashboard lists the calls of both.

What held in the same run:
- 3 workers, 240 calls at once: each saved exactly once, in one file, also after a worker is killed. Each worker has its own dashboard address, and each shows the runs of all;
- `--reload` through 5 edits and a syntax error;
- same exit codes and similar stop times as without openhood;
- streams up to 200 MB, 50 WebSockets at once.

### Real AI backends

Copies of two existing projects, the compliance assistant and gpt-researcher, with local stand-ins for the models, the search and the web. The tester compared openhood with its own recorder. The failures were reproduced a second time with its small apps.

| | Example | Must show | Shows |
|---|---|---|---|
| **6.11 Wrong project folder** (serious) | gpt-researcher has `backend/requirements.txt`; its engine is in `gpt_researcher/`, next to `backend/` | 663 function calls for a report | 56: `backend/` is taken for the whole project. With `root` set by hand: 663 |
| **6.12 A returned key in clear** (serious) | `def get_api_key(): api_key = ...; return api_key`, then `k = get_api_key()` | `•••` everywhere | `api_key` is hidden; the returned value and `k` are saved as text |
| **6.13 A normal end shown as an error** | a loop reads a stream and ends on `except StopAsyncIteration: break` | handled by that function | not handled |
| **6.2 again** | one line follows a redirect: two requests | two requests, both replies readable | glued together, the second one "231 bytes, not text" |
| **6.3 again** | first LangChain `ainvoke` | `POST ...` | a zero byte before and after |
| **6.14 Empty fields left out** (to decide) | `State(text="hi", tags=[], opt=None, n=0, d={})` | all 5 fields, or a sign that some are empty | `State(text='hi', n=0)`. Done on purpose, not documented |

Also to decide:
- one line that sends 3 requests counts as 1 external call;
- a task still running when the request ends shows no lines.

What held in the same run:
- same answers with and without openhood;
- functions, number of calls, links and lines that ran equal to the tester's recorder on every request, up to 663 calls in one (for gpt-researcher, with `root` set);
- 8 requests at once: nothing mixed, all 87 model calls seen. Neither project has uvloop installed, so 6.1 does not show here.

The code of gpt-researcher takes about 50 s to read, the compliance assistant about 9 s: see 6.9 and 6.10.

### Dashboard in a browser

The smallest app showed 11 of them 3 times out of 3, and none after the fixes. Headless Chromium, 6 window sizes, light and dark.

| | Example |
|---|---|
| **6.15** Runs page unreadable when narrow | at 820 px the rows print over each other; at 1024 px the Compare button is cut off |
| **6.16** Overview does not update | open it, call a route, wait 15 s: nothing, until another tab is visited. Then each new run sends the Routes list back to the top |
| **6.17** Fit does not fit large graphs | a chain of 47 functions: 23 of 48 cards stay outside |
| **6.18** An empty required field is sent | `def text(q: str)`, press Play with `q` empty |
| **6.19** Secrets typed in a plain field | `SecretStr`, `x-api-key` |
| **6.20** No back button | after a click on a violet call in the API function panel |
| **6.21** A run stopped by the user is a red "error" | the docs say "not finished" |
| **6.22** External calls: "x 1" twice | one function called twice: the docs say one row "x 2" |
| **6.23** Map opens on another route | the first in alphabetical order, not the first of its list |
| **6.24** Map: loop of a recursive function | cut at the top, no arrowhead |
| **6.25** Small looks | deprecated routes struck through instead of faded; phone width (390 px): theme button half outside; API page scrolls 2 px sideways |
| **6.10 again** | runs of the first 0.5 to 1 s without functions, on a 2-function app |

---

## 7. Not tested yet

| Area | State |
|---|---|
| Real Redis server, `asyncpg`, `psycopg_pool`, SQLAlchemy async | not installed here |
| HTTPS, reverse proxy, Docker, connections open for hours | not tested |
| Firefox, Safari, touch | not tested |
| Real model providers (HTTPS, HTTP/2) | not planned: it costs money |
| Linux, Windows, Python 3.13 and later | not tested |

---

## 8. Found by set D: slowdown and memory

Apple M4 Pro, Python 3.12, uvicorn, one worker. Medians. No limit is documented, so a cost is not a failure. Light work was running on the same machine during
part of this set, so the times are approximate; the rows marked * were measured again on a quiet machine.

| Request | Without | With |
|---|---|---|
| no function call * | 0.29 ms | 0.6 to 0.7 ms |
| 100 calls * | 0.37 ms | 2.7 ms |
| 1,000 calls * | 1.1 ms | 20 ms |
| 10,000 calls | 4.2 ms | 148 ms |
| one loop of 1,000,000 passes | 37 ms | 1,022 ms |
| 50 ms wait and 3 calls | 53 ms | 56 ms |
| 10 at once, 100 calls | 4,399 requests/s | 284 requests/s |

- The limits (20 passes of a loop, 5,000 functions) cap what is kept, not the time.
- Memory: 54 MB without, 87 MB with, flat over 24,000 light requests. A run of 5,000 calls takes about 20 MB until it is saved: 100 of them reached 2.0 GB, then it came back down.
- Each start reads the code in another process: 1.4 s of CPU for 1 file, 15 s for 300 files.

| | Example | State |
|---|---|---|
| **8.1 Runs not saved under fast traffic** | 1,500 requests in a row at 1,950/s: about 1,092 saved. Nothing lost at 700/s; 7,771 of 8,000 at 1,000/s | open. At most 1,000 runs wait to be written. The Overview says how many were lost; the terminal does not |
| **8.2 Runs lost when the app stops while many wait** | 40 requests of 5,000 calls, then stop: 28 saved | open. Writing goes on for 3 s at most after a stop |
| **8.3 README against itself** | "every call from any client is saved" and "only during a run started from the dashboard" | fixed: the second was wrong |

## 9. The code reorganised

Files moved into `analysis/`, `recording/`, `storage/`, `dashboard/`; two functions of 710 and 324 lines became the classes `Swagger` and `Routes`. Behaviour must not change:
- the 288 routes of 52 projects and their documentation are identical before and after;
- all sets give the same counts;
- same speed: 1,000 calls, 19.74 ms before and 19.75 ms after.

**Found on the way:** reading the same code twice can give a few different "uses" links. Example: `test_projects/33_streaming_generators`, 8 readings by the old code,
4 different results; `__exit__` uses `seconds` in some and not in others. It comes from Jedi, and it was there before. Open.

**9.1** The cards of the Map panel touched the line under its title: 0 px, now 14 px.

## 10. Block 3a: the recorder

`tests/part_3a`, 1,266 tests, written from `SPEC.md` without reading the code, except project 28 and the corrections of the rules. Python 3.12 to 3.15, FastAPI 0.143.5 and 0.168.4, asyncio and uvloop: all pass on macOS.

| Found and fixed | Example |
|---|---|
| Work for another request in the graph | a worker started by A reads a queue and does the job of B |
| Functions missing | a pool thread that worked once for another request; a task made with an empty context |
| A whole run missing | an input whose class raises when it is read |
| Secrets shown | after a line end, in a cookie, as the key of a dictionary |
| The app sees OpenHood | `__getattr__` of an object was called; an object stayed in memory after its request |
| The start could block for seconds | the dashboard asked the network for the name of the machine |
| `__annotate__` shown as a function | Python 3.14 |
| A question of the dashboard fails with `KeyError` | seen once on GitHub: a run saved between two reads of the file. A question now reads everything from the same moment |

Not decidable, so left out of the graph: see "What may be missing" in `SPEC.md`.

**Open, for the display:** six checks fail, before and after this change. Browser: `aggregate`, `recent`. Dashboard, set t6: rows of the graph over each other at 820x1180 and 390x800, light and dark.

## 11. Block 3b: saving

`tests/part_3b`, 141 tests, written from `SPEC.md` without reading the code. Python 3.12 to 3.15: all pass on macOS.

The tests do not depend on the speed of the machine: they also pass on a Mac slowed down with `taskpolicy -b`. The watcher, recorder and setup tests were corrected in the same way.

| Found and fixed | Example |
|---|---|
| Runs lost in a rush | 1,500 requests of 50 calls at once: 400 lost, now none |
| Nothing saved after a second start in the same process | `with TestClient(app)` twice |
| Runs lost while the file has a problem | disk full, or held by another program: they now wait in memory |
| Workers that start together | Python 3.14: some stayed on `database is locked` |
| A run lost because of one character or one number | half of an emoji, status 600, JSON of 100,000 levels |
| The dashboard answers 500 | the file is damaged or held: it now says why |
| Only the last value of `?q=a&q=b` | the same in a form |
| Runs lost when two processes find the same damaged file | the second one put aside the new file of the first one |
| Runs lost after a restart in the same process | the thread of the previous start was still ending, after a lock |
| A damaged file replaced by another one | two of them put aside in the same second |

One expected answer was corrected: the line of an old call is where its function is in the code now, because the dashboard opens the code there.

**Why it was slow:** Python gives its turn to the app at each SQL statement. 1,000 rows on a busy app: 595 ms one by one, 46 ms with 200 rows per statement.

| | Before | Now |
|---|---|---|
| One run of 3 calls, of 50, of 2,000 | 0.35, 1.5, 53 ms | 0.17, 0.7, 36 ms |
| Memory, 120 runs of 2,000 calls at once | 1,465 MB | 188 MB |
| 2,500 small requests at once | 481 requests/s | 572 requests/s |
| 700 requests of 50 calls at once | 264 requests/s | 239 requests/s |

The last line is slower: the runs are now saved during the rush, and no longer after it.

**Tried and removed:** a log in the file, where runs wait before they are saved. It saved no more runs, and 1,499 still waited there after a normal stop.

## Block 3c: the dashboard (2026-12-25)

A subagent that had not seen the code wrote the tests from a description of each page (`tests/part_3c/spec/`): 498 tests, in a real browser. What they found, all fixed:

| Page | Bug | Example |
|---|---|---|
| Overview | A returned key changed | `<b>bold</b>` lost its tags |
| Overview | An age that never changes | "just now" after 5 minutes without a request |
| Overview | The page emptied when the app stops | the numbers went to 0 |
| API | Numbers changed in an answer | `6.0` shown as `6`, and the end of a 20-digit number lost |
| API | A long answer cut without a word | 1 MB: it now says "The first N of M bytes" |
| Runs | Runs missing in the list | more than 100 requests between two updates |
| Runs | Path and messages wrong | `/files/a/b/c`: only the end of the path was shown |
| Runs | What is read moves | a new run pushed the list down |
| Runs | The names of errors and addresses squashed | two errors in one run |
| Map | Another route mixed in | "Returns" and "Called by" of a function used by two routes |
| Map | A neighbour opens the wrong function | two functions named `load()` |
| Map | A tag covers the other one | an address and `AuthenticationError` on the same function |
| All | Addresses in no defined order | called as often as each other: they followed their port, now the first called is first |

**Expected answers that were corrected, because the description was wrong:** the list follows the order in which requests ended, as the saving tests ask; a function that goes on after its client left is a complete run; closing Compare from another page stays on that page. In the older sets: two titles the page no longer has, and hidden columns counted as rows over each other.

**Tests that depended on the machine, found by the CI:** the name of the folder of the repository; a port another program can take; a run compared with what the client waited, while the answer can arrive just before the function is over.

**The code of the pages:** `page.js` (1,373 lines) is now 21 files in `static/js/`, and `style.css` 6 files in `static/css/`, without the rules nothing used. 105 pictures of the pages, before and after, are the same to the pixel.
