# Block 3b: saving

What it must do, for someone who has never seen OpenHood. It is the reference for the tests.

## In one sentence

**Every request that ended is kept, and read back later exactly as it was recorded.**

```python
app = FastAPI()
openhood(app)        # each request is recorded, then saved in a file, then shown by a dashboard
```

## User stories

| | As a developer | I expect |
|---|---|---|
| 1 | I send a request | it is in the list a moment later, once |
| 2 | I restart my app | all my requests are still there, with the same content |
| 3 | I open a request again tomorrow | the same functions, inputs, outputs, errors and outside calls as today |
| 4 | I send thousands of requests at once | they are all there after a while. If some are not, the dashboard says how many |
| 5 | I stop my app just after a request (`Ctrl+C`, `docker stop`) | the request is there at the next start |
| 6 | My app is killed (`kill -9`, out of memory) | the app starts normally, the old requests are there, all that was listed is there |
| 7 | I run several workers (`uvicorn --workers 3`) | one list, with the requests of all of them, each once |
| 8 | I work on two projects, or two apps of one project | their requests are not mixed |
| 9 | I use my app for months | the last 10,000 requests are kept, the older ones deleted. What was learned from them stays in the Map |
| 10 | My disk is full, the folder cannot be written, the file is damaged or deleted | my app works as if nothing happened, and the dashboard says why requests are not saved. When the problem is gone, saving goes on, at the latest after a restart |
| 11 | I send a password | it is in none of the files that OpenHood writes, at any moment |
| 12 | I update OpenHood | the requests saved by the older version are still there |
| 13 | My request has strange content (emoji, broken Unicode, null characters, huge numbers, unusual status codes, no body, a very large body) | it is saved like the others |
| 14 | The same process starts my app again (`with TestClient(app)` twice, a server started again in a script) | the requests of the second time are saved too |

## Precisely

- **Ended**: the last byte of the answer was sent and the background tasks are over, or the request failed, or its client left. A request still running when the app stops may be missing.
- **Listed**: `lost` of the dashboard counts the requests that were not saved. `listed + lost` is always the number of requests that ended since the start. `lost` is 0 as long as fewer than 10,000 requests are waiting to be saved.
- **Order**: newest first, in the order the requests ended. `id` grows and is never used twice, also after a restart or after old requests were deleted.
- **All or nothing**: a request is listed with everything it has, or not at all. Never with a part of its calls.
- **The stop** ends by itself, also when many requests wait or when the file is held by another program: OpenHood writes for 8 seconds at most. What could not be written before the stop is counted and said in the terminal. A request that ended well before a normal stop, with a file that can be written, is there at the next start.
- **One bad request** never prevents the others from being saved.
- **Kept**: a little more than 10,000 at some moments is accepted (up to 10,100).
- **The app is not changed**: same answers and same errors, whatever happens to the file. A request never waits for the disk.
- Texts: a character that UTF-8 cannot hold (a lone surrogate) is replaced; long values are cut by the recorder, before saving.
- A secret (`password`, `api_key`, `Bearer ...`, cookies...) is written `•••`. The files in `OPENHOOD_DATA` never hold one, not even for a moment, not even after a kill.

## What a saved request holds

The app can follow a request sent from the dashboard while it runs (`/api/run`), and read it once saved (`/api/saved`): both must say the same.

| Of | Fields |
|---|---|
| the request (`run`) | `method`, `route` (the template: `/books/{id}`), `path` (as called), `status`, `started_at` and `duration_us` (microseconds), `source` (`dashboard` or `http`), `stopped`, `dropped`, `input` (JSON text: `path`, `query`, `body`), `output`, `output_type`, `output_size` |
| each call | `step`, `parent_step`, `order_no`, `qualname`, `file`, `line`, `input` (`[{name, value}]`), `output`, `start_us`, `duration_us`, `items`, `error_no`, `detail` (`lines`: how many times each line ran...) |
| each error | `no`, `exception`, `message`, `raised_step`, `caught_step`, `escaped`, `line` |
| each outside call (`external`) | `step`, `line_offset`, `host`, `port`, `times` |

## How to read it

- `openhood(app, port=8770, root=FOLDER)` opens a dashboard on its own port, and prints `[openhood] http://127.0.0.1:8770` once ready. If the port is taken, it takes another one and prints it. `root` is the project: only functions written there are recorded.
- With several workers, each prints its own address. Each dashboard shows the requests of all; `lost` is its own.
- `OPENHOOD_DATA` is the folder where requests are kept. Inside, each app has its own folder with `runs.db` and other files.
- `GET /api/runs` gives `{"runs": [...], "total": ..., "lost": ..., "failed": ...}`: the 100 most recent, newest first; `?before=ID` the 100 before that one, `?after=ID` those after. `failed` is the reason why requests are not saved, or null.
- `GET /api/saved?id=ID` gives `{"run", "calls", "errors", "external", "new"}`; 404 when it does not exist.
- `GET /api/overview` gives totals per route; `GET /api/known` what was learned from all requests: `routes`, `functions`, `calls`.
- `POST /api/run` with `Content-Type: application/json` and `{"route": "/books/{id}", "method": "GET", "path": "/books/3", "query": "", "headers": [], "body": BASE64}` sends a request from the dashboard and gives `{"id": ...}`; `GET /api/run?id=ID&since=0` gives its `events` and `done`.
- `line` of a call is where its function is in the code now, so that the dashboard can open it; 0 when it is no longer there.
- A request that matches no route is not listed. FastAPI's own pages (`/docs`, `/openapi.json`) are not either.
- A request is listed a moment after its answer: wait for it, without a fixed delay.
- With a server, the app starts when its lifespan starts. Without lifespan events (`TestClient(app)` without `with`), it starts at the first request.
