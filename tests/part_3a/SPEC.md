# Block 3a: the recorder

What it must do, for someone who has never seen OpenHood. It is the reference for the tests.

## In one sentence

**For each request, every function of the project that ran is noted once, with the function that called it, and never in another request.**

```python
app = FastAPI()
openhood(app)

@app.get("/books/{book_id}")
async def get_book(book_id: int):      # call 0, called by nobody
    book = find_book(book_id)          # call 1, called by 0
    return format_book(book)           # call 2, called by 0
```

## Which functions

A call is one execution of a function: a function called 3 times is 3 calls.

| Noted | Not noted |
|---|---|
| Functions and methods written in the project: `def`, `async def`, nested, decorated, recursive, special methods (`__init__`, `__enter__`...), properties | Functions of Python and of libraries |
| Generators, async generators, context managers made from them: one call each, however many items they give | `lambda`, comprehensions, the body of a class or of a module |
| Dependencies, middlewares, exception handlers and background tasks written in the project | What runs in another process |
| | What runs outside any request |

Only the first 5,000 calls of a request are noted; `dropped` counts the others.

## Who called it

1. The closest function of the project above it, in the same task or thread. Libraries in between do not count: `get_book` calls a library, which calls `on_result`: `get_book` called `on_result`.
2. When there is none in this task or thread: the function of the project that started the task, or that gave the work to the thread.
3. When there is none either: nobody (`null`). It is the case of the route, of a dependency, of a background task run by the framework.

A coroutine or a generator runs nothing when it is created: its caller is the function that makes it start.
A decorator's `wrapper` written in the project is a function like the others, between the caller and the decorated one.

## Which request

- A call is in the request that caused it, with many requests at the same time, in tasks, threads and thread pools.
- **A call is never in a request that did not cause it.** A worker (thread or task) started during request A, which then takes work of request B from a queue (`asyncio.Queue`, `queue.Queue`), puts nothing of B in A.
- The route, its dependencies, its middlewares and its background tasks are the request itself, not workers: what they do is theirs, also with something they read from a queue.

What may be missing, because Python gives nothing to decide with:

- What a worker does for another request.
- What a worker does with jobs of several requests that it took before starting to work.
- What a task or a thread does after it took an object that another request made and put in the queue for the first time: a new connection looks like a job. A number, a text or `None` always looks like a job.
- A call that starts after its request is over.
- A callback given to the event loop with a context of its own: `loop.call_soon(function, context=Context())`.

## What is said of each call

| Field | Value |
|---|---|
| `qualname` | the function: `Shop.sell`, `outer.<locals>.inner` |
| `file` | its file, from the project's folder |
| `step` | its number: grows in the order the calls started |
| `order_no` | one more than everything that had to finish before: greater than its caller's, and shared by calls that overlap (tasks, threads, a generator or a dependency still open) |
| `input` | its arguments, by name, as text. `self` and `cls` are left out |
| `output` | what it returned, as text. Nothing for a generator |
| `error_no` | not null when an exception came out of it. Being cancelled, and `StopIteration` or `StopAsyncIteration` from an iterator that has nothing more to give, are not errors |

Values are those of the moment: an argument changed later by the function is shown as it was at the start.
A value that cannot be turned into text never removes the call.

## Secrets

`•••` replaces, everywhere in a request, the value of an argument, a variable, a field or a header whose name looks like a secret: `password`, `api_key`, `token`, `authorization`, `cookie`... and texts that have the form of a key: `Bearer ...`, `sk-...`, a JWT, `user:password@host`.
A secret is also known by the names in the code of a function: `self.api_key = given`, `API_KEY`. The values of cookies are secrets, whatever their name.
A short value, a number or a plain word is hidden under its own name only.

## The app is not changed

With and without OpenHood: same answers, same errors with the same messages, same order of what the functions do, same values.
One exception: Python tells about a call one level deeper in the stack, so a recursion can stop one level earlier.
The text of an exception is asked once, as Python does to print it.
OpenHood never runs another method of the app's objects that changes them, never consumes an iterator or a generator, and never keeps an object alive once its request is saved.

## How to read it

- `openhood(app, port=8770)` opens a dashboard on its own port, and prints `[openhood] http://127.0.0.1:8770` once ready. If the port is taken, it takes another one and prints it.
- `GET /api/runs` gives `{"runs": [...], "lost": ...}`: the 100 most recent, newest first; `?before=ID` gives the 100 before that one.
- `GET /api/saved?id=ID` gives one request: `run` (with `path`, `status`, `dropped`) and `calls`. Each call has `step` (its number in this request), `parent_step` (the `step` of its caller, or null) and the fields above.
- A request is listed a moment after its answer: wait for it, without a fixed delay. A request that matches no route of the app is not listed, even when a middleware answers it.
- `OPENHOOD_DATA` is the folder where the requests are kept. The project is the folder of the app: given with `openhood(app, root=...)`.
- OpenHood does nothing under pytest: the app must run in its own process, without the `PYTEST_*` variables.
