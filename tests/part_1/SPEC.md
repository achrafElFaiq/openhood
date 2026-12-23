# Part 1: reading the app and showing it

What this part must do, for someone who has never seen OpenHood. It is the reference for the tests: when the package and this page disagree, one of them is wrong and must be corrected.

## In one sentence

A developer adds one line to a FastAPI app, starts it as usual, and gets a local web page that describes the app correctly: its name, its routes and their documentation.

```python
from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Bookshop", version="1.0")
openhood(app)
```

Only what the app **is** belongs to this part. What happens when a route is called does not.

## The flow

| Step | When | What happens |
|---|---|---|
| 1. Install | `openhood(app)` is executed | OpenHood attaches itself to the app. No page is opened, no port is used, nothing is printed. The line can come before or after the routes are added |
| 2. Start | The server has started the app | The page is served on its own port, and its address is printed: `[openhood] http://127.0.0.1:8770` |
| 3. Read | The page is opened or reloaded | The app is read **at that moment**, from the running app itself, never from its source files. A route added since the last time is there |
| 4. Show | Just after | The Overview view and the API view display what was read |
| 5. Stop | The server stops | The page closes with it, without an error and without delaying the stop |

## Setting it up

`openhood(app, port=8770, host="127.0.0.1", root=None)`

- **Called means on.** No environment variable turns it on or off.
- **Under pytest it does nothing**: no page, no port, no line printed.
- **`host`**: `127.0.0.1` by default, this machine only. `"0.0.0.0"` or `"::"` opens the page to other machines.
- **`port` taken**: another free port is used, and printed. If the page is open to other machines, it does not open instead, and the reason is printed: a container would not publish another port.
- **The app takes its own port first**: the page opens up to 0.3 s after the app has started.
- **`root`** is the project's folder. Without it, the folder is found from the file that calls `openhood(app)`: the closest folder above it with `pyproject.toml`, `.git`, `setup.py` or `requirements.txt`, or the folder the app was started from when there is none. A wider folder is taken when the app also runs project code that is next to it, in the same repository. A value that is not an existing folder is an error.
- **Called twice on the same app**: one page. The second call is ignored, with a message.
- **Two apps**, each with its own call: two pages, each describing its own app.

## What is read

Two sources, both given by the running app:
- **the app and its route objects**, for the list of routes and the function behind each one;
- **its OpenAPI document**, the one Swagger uses, for bodies, responses and schemas.

### The app

| Field | Value |
|---|---|
| `name`, `version`, `summary`, `description` | As given to `FastAPI(...)`, with the values computed by the code: a title read from settings shows the real title. FastAPI's defaults when nothing is given |
| `tags` | The tags declared on the app, in order, with their descriptions |
| `openapi` | The OpenAPI document of the app, the same as the one the app serves. Only the address FastAPI adds to `servers` for a root path is missing: it depends on the request |
| `problem` | Nothing normally. The reason, when the document cannot be made |

### Which routes

**Every route a user can call is listed, once per method.** Wherever it comes from:
- written on the app, on a router, on routers inside routers, with every prefix;
- added in a loop, by a function, under a condition that is true, without a decorator, during the start of the app or later;
- in another app mounted in this one, at any depth, FastAPI or Starlette, with the full path;
- WebSocket routes, with the method `WEBSOCKET`;
- hidden from the documentation (`include_in_schema=False`);
- coming from a library, such as a ready-made login router;
- made with Starlette rather than FastAPI. A handler that accepts any method is listed once, with the method `ANY`.

**Not listed:**
- the pages FastAPI adds by itself, at whatever address: `/docs`, `/docs/oauth2-redirect`, `/redoc`, `/openapi.json`, also those of mounted apps. A page the developer writes at `/docs` is theirs, and listed;
- folders of static files, and mounted applications that have no route list;
- `HEAD`, when the same route also has another method;
- routes that were never added to the app: a router that is not included, a condition that is false.

The same method and path registered twice is listed twice.

### For each route

| Field | Value |
|---|---|
| `method`, `path` | `GET`, `/books/{book_id}`: the full path with prefixes, as declared, `{name:path}` included |
| `function` | The name of the function behind the route, as written after `def`. Behind a decorator that uses `functools.wraps`, or a `functools.partial`: the original function. For a class used as the handler: the class. For an object that can be called: its `__call__` |
| `file` | For a function of the project: its path from the project's folder, `app/routes/books.py`: where the function is written, not where the route is added. For a function of a library: the name of its module. Empty when there is no real file |
| `line` | The first line of the function, its decorators included |
| `summary`, `description` | As written by the developer. The description is the docstring when none is given, also for a WebSocket route and a route made with Starlette. For a `functools.partial`, FastAPI gives Python's own text about `partial`, and so does this page |
| `tags`, `deprecated` | Those of the route and those given when its router was included, as in the OpenAPI document |
| `in_schema` | False for a route hidden with `include_in_schema=False`, true for the others |
| `openapi_extra` | As given |
| `parameters` | See below |
| `parameters_known` | False for a route made without FastAPI, whose parameters cannot be known |

### Parameters of a route

Everything the route asks for, **its dependencies included**, at any depth: those of the route, of its router and of the app. Each one once.

| Field | Value |
|---|---|
| `in` | `path`, `query`, `header`, `cookie` or `body` |
| `name` | The name in the request: the alias or validation alias when there is one, `x-token` for a header written `x_token`. For a JSON body: the name of the argument, `order` |
| `type` | The type, as text and without its module: `int`, `list[int] \| None`, `Order`, `list[Line]` |
| `required` | True when a request without it is refused |
| `default` | The default as Python writes it: `'z'`, `1`. Nothing when there is none, when it is `None`, or when it is made by a function |
| `media_type` | For a body: `application/json`, `application/x-www-form-urlencoded`, `multipart/form-data` as soon as one part is a file. Nothing otherwise |

A Pydantic model that holds the query, the headers, the cookies or a form counts as its fields, one parameter each, also when it is optional (`Page | None`). A JSON body stays one parameter, with its model as the type.
Special arguments (`Request`, `Response`, `BackgroundTasks`, `WebSocket`, security scopes) security schemes and the results of dependencies are not parameters.

## What is shown

**Overview**: the app's name and version as the title, and every route with its method and path. A route never called says "Never run".

**API**:
- the routes, grouped by their first tag, in the order the app declares its tags (undeclared tags after, in the order they appear), with the description of each tag. Routes without a tag come last, under "No tag". No groups when no route has a tag;
- for each route: method, path, title or first line of its description, function and file;
- opened, a route shows its documentation, a form with its parameters and body, its declared responses with an example and the schema, and the marks "deprecated" and "hidden in Swagger". A WebSocket route has no form;
- under the routes, the schemas of the app;
- a filter on the method, path, file, tag and summary.

A route outside the app's OpenAPI document (hidden, WebSocket, in a mounted app) shows its parameters, not its responses: nothing declares them.

Everything written by the developer is shown as text, never run as HTML.

## When something goes wrong

- **One unusual route or value never takes the rest away.** The page opens, and the others are listed.
- **The OpenAPI document cannot be made**: the routes are listed all the same. The API view says "OpenAPI document not available:" and the reason. Responses and schemas are missing.
- **The page cannot open**: the reason is printed, and the app runs normally.

## What it must never do to the app

- Change an answer, a header or a status.
- Change the app's own documentation, also for a route added after the page was opened.
- Stop the app from starting, or from stopping.

## Where to look

With the address printed at the start:

| Address | Gives |
|---|---|
| `/api/app` | Everything of "What is read", in JSON: `project` (the name of the project's folder), `name`, `version`, `summary`, `description`, `tags`, `routes`, `openapi`, `problem` |
| `/` | The page |

## Not to be tested here

- Runs, the graph of a run, the Map: other parts.
- An app that never calls `openhood(app)`.
- Linux, Windows, other versions of FastAPI than the one installed: later.
