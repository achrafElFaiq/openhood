# Block 2: the watcher

What it must do, for someone who has never seen OpenHood. It is the reference for the tests.

## In one sentence

**Every request that is for a route of the app is listed once: none missing, none twice, none invented.**

```python
app = FastAPI()
openhood(app)          # anywhere before the app starts: before or after the routes and the middlewares
```

## What is listed

| Case | Listed |
|---|---|
| Any method, `HEAD` and `OPTIONS` included, when a route of the app accepts it | once |
| Any answer: success, redirect made by the route, refused, invalid, crash | once |
| A request for a route, refused or answered by a middleware or a dependency before the route runs | once |
| A route in a router, in a router inside a router, in a FastAPI or Starlette app mounted in this one, for one host, from Starlette | once |
| A route added while the app runs | once |
| A route hidden from the documentation, or that comes from a library | once |
| A WebSocket: accepted, refused, or cut. Listed when it is over | once |
| A visitor who leaves before the end | once, when the app is done with it |
| Many requests at the same time, on one or several workers | each once |
| A request the app sends to itself without the network | once, and so is the one that caused it |

## What is said of each request

| Field | Value |
|---|---|
| `method` | the one that was sent; `WEBSOCKET` for a WebSocket |
| `path` | the address that was sent, decoded, without the query. What the server adds in front of it (`uvicorn --root-path /api`) is not in it |
| `route` | the route it was for, as declared: `/books/{id}` |
| `status` | the one the visitor received; 101 for an accepted WebSocket. Not defined for a visitor who leaves before any answer. When the app crashes before it answers, it is 500: for a WebSocket, some servers send another one |

## What is not listed, on purpose

- FastAPI's own pages: `/docs`, `/redoc`, `/openapi.json`
- An address that matches no route, or a method that no route accepts there
- The redirect the framework makes for a missing or extra last `/`
- The check a browser sends before a CORS request (`OPTIONS`), unless a route accepts `OPTIONS` at that address
- Static files, and a mounted app that is a plain ASGI function

## What it can never see

- What the server refuses before the app: malformed HTTP
- What is answered by a layer the developer puts around the app: `app = MyLayer(app)`
- A request that is still running when the server is killed
- A request whose address one middleware changes, when another middleware then refuses it: it is listed only if the address that was sent matches a route

## The app is not changed

With and without OpenHood, a visitor receives the same status, headers and body, and the app receives the same request.
An error of the app still reaches the server, which logs it as usual, and a request that is cancelled is still cancelled.
The app's own list of middlewares (`app.user_middleware`) stays the same.
One exception: with `FastAPI(debug=True)`, the page of a crash lists every layer the request crossed, and OpenHood is one of them.

Called once the app has started, inside its lifespan for example, `openhood(app)` raises an error that says so.

## Limits

- The last 10,000 requests are kept, sometimes up to 100 more.
- When requests arrive faster than they can be saved, some are not listed. `lost` counts them exactly: listed + `lost` = received. Each worker counts its own.
- With a normal stop of the server, the requests already answered are listed after a restart. OpenHood takes 8 seconds at most to save them, and says how many are missing. Normal means that the server lets the app finish its lifespan: hypercorn with several workers does not.
- A request is listed when it is over. hypercorn and granian never tell a WebSocket route that only sends that its visitor left: the request goes on.

## How to read the list

- `openhood(app, port=8770)` opens a dashboard on its own port, and prints `[openhood] http://127.0.0.1:8770` once ready. If the port is taken, it takes another one and prints it.
- `GET /api/runs` on that address gives `{"runs": [...], "total": ..., "lost": ..., "failed": ...}`: the 100 most recent, newest first. `?before=ID` gives the 100 before that one. `id` grows with each request saved.
- A request is listed a moment after its answer: wait for it, without a fixed delay.
- `OPENHOOD_DATA` is the folder where the list is kept. The same app started again with the same folder shows it again. Several workers share it: any of their dashboards shows everything.
- OpenHood does nothing under pytest: the app must run in its own process, without the `PYTEST_*` variables.
