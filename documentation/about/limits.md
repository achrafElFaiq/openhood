# Limits

This page lists what OpenHood keeps, what it cannot see, and what has not been tested yet.

## What is kept

| | Limit |
|---|---|
| Runs | The last 10,000 |
| Function calls per run | The first 5,000 |
| Passes of a loop | The first 20, per line |
| Content of one outside call | About 256 KB |
| Long values | Cut |

## What is not seen

- Requests and answers of libraries written in C, such as `psycopg` talking to Postgres: the address is shown, not the content.
- With `uvloop`: the address of each call, not its content.
- Some connections opened by C libraries (gRPC, for example) can be missed.
- A request whose address is changed by one middleware, then refused by another: it is not listed.
- WebSocket routes cannot be run from the dashboard. Their runs appear when they close, without their messages.
- A file the app loads again by itself, with `importlib.reload` for example: restart the app to update the Map. `uvicorn --reload` and `fastapi dev` restart it.
- A file edited while the app runs, without a restart: the panel of a function shows the new code, next to the values of the code that ran.
- What a background worker does for a request that gives it a job through a queue: it is not in the graph of that request.
- A worker started by a request, that takes jobs of other requests without `queue.Queue` or `asyncio.Queue` (a shared list, for example): its work can appear in the request that started it, while that one is still open. A worker started with the app is not concerned.
- A function that a library runs in a thread: it is shown, without the card of the library.
- On a route that comes from a library, an `HTTPException` the library raises itself: it is shown by its status and output, not in the errors.

## Under heavy traffic

- 10,000 runs at most wait to be saved, or fewer when they are large. Above that, they are not saved. The Overview says how many.
- When the app stops, the runs that wait are saved for 8 seconds at most. The terminal says how many are missing.
- When the app is killed, the runs that are not in the dashboard yet are missing. The same with `uvicorn --lifespan off`, which does not tell the app that it stops.

## Not tested yet

Windows, Firefox and Safari, HTTPS, reverse proxies and Docker.

Each change is tested on Linux with Python 3.12 to 3.15, and the dashboard in Chromium.

Every test and every bug found: [`docs/testing.md`](https://github.com/achrafElFaiq/openhood/blob/master/docs/testing.md).
