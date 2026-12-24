# What is tested

`python run.py` runs everything; `--set graph`, `--only 08_tasks`, `--list` to choose.
The apps say themselves which function ran and who called it ([library/truth.py](library/truth.py)). [compare.py](compare.py) compares it with the dashboard.

## The graph, one request at a time (sets `graph` and `order`)

- [Plain calls](projects/01_plain_calls/app.py): `def` and `async def` routes, loops, recursion, calls in arguments.
- [Methods](projects/02_methods/app.py): inheritance, properties, special methods, metaclass, descriptor, dataclass.
- [Decorators](projects/03_decorators/app.py): one, several, async, a class, made during the request, on a route.
- [Nested functions](projects/04_nested_functions/app.py): closures, and what is not noted (lambdas, comprehensions, bodies of classes).
- [Generators](projects/05_generators/app.py): read whole, in part, closed, thrown into, sent to, started elsewhere, recursive, context managers.
- [Async generators](projects/06_async_generators/app.py): the same, and closed by the event loop.
- [Exceptions](projects/07_exceptions/app.py): handled, crossing, raised again, chained, in `finally`, groups, unhandled.
- [Tasks](projects/08_tasks/app.py): await chains, gather, TaskGroup, cancelled, timeouts, left alone, eager.
- [Threads](projects/09_threads/app.py): to_thread, executors, pools, raw threads, threads starting threads, other event loops.
- [Callbacks](projects/10_callbacks/app.py): functions called by Python, by libraries and by the event loop.
- [Contextvars](projects/11_contextvars/app.py): the app's own variables, copied contexts, empty contexts.
- [Dependencies](projects/12_dependencies/app.py): sync, async, `yield`, nested, classes, refusing, told of an error, validators.
- [BaseHTTPMiddleware](projects/13_base_middleware/app.py) and [plain ASGI middlewares](projects/14_asgi_middleware/app.py), also when they answer by themselves.
- [Exception handlers](projects/15_exception_handlers/app.py): own errors, HTTP errors, bad requests, anything.
- [Background tasks](projects/16_background_tasks/app.py): sync, async, broken, given by a dependency.
- [Streaming](projects/17_streaming/app.py): async and sync generators, broken in the middle, a route that yields.
- [WebSockets](projects/18_websockets/app.py): an echo, two tasks on one socket.
- [Many calls](projects/19_many_calls/app.py): exactly 5,000, one more, 9,001, in tasks, 700 levels deep.
- [The app calls itself](projects/20_calls_itself/app.py): async, sync, and without the network.
- [Workers started with the app](projects/21_workers_started_with_the_app/app.py): tasks and threads, three of each.
- [Queues that are not workers](projects/28_queues/app.py): a pool of connections, a request that waits for another one, a full queue, a timeout.
- [A project in several folders](projects/23_package/app.py): `file`, a router, a mounted app, an import during a request.

## The rest

- `many`: all the routes of a project at the same time, six times each, each request with its own name.
- `workers`: [a worker started by one request](projects/22_workers_started_by_a_request/app.py) works for others, after the end of the first or while it is open.
- `values`: [values shown as they were at that moment](projects/24_values/app.py); hostile, huge, recursive and lazy values do not remove a call (set `graph`) and are not touched (set `unchanged`).
- `unchanged`: every route without and with OpenHood: same answer, same order; and [what the app sees of itself](projects/27_what_the_app_sees/app.py).
- `freed`: [objects are destroyed](projects/25_objects_are_freed/app.py) once the request is saved.
- `secrets`: [made-up secrets given in many ways](projects/26_secrets/app.py) are nowhere in the answers of the dashboard, not even in part.
- `combinations`: 1,914 small graphs written by [combinations.py](combinations.py): 12 kinds of caller, 19 ways of starting, 12 kinds of callee, 3 ways of ending.
- `checker`: [wrong graphs given on purpose](checker.py) are refused, right ones are accepted.

## Written to break it

- [Workers of an open request](projects/30_workers_of_an_open_request/app.py): jobs of two requests by turns or all waiting, in the six kinds of queues, with equal items.
- [Ways of taking a job](projects/31_ways_of_taking_a_job/app.py): `wait_for`, polling, `get` in a task or a thread of its own, a generator, `iter`, several jobs before working.
- [Queues without jobs](projects/32_queues_without_jobs/app.py): connections given back or created by another request, questions and answers, streams.
- [Ways of giving a job](projects/33_ways_of_giving_a_job/app.py): by a task, a timer, a thread; put back, changed in the queue, waiting for a place.
- [After a job of another request](projects/34_after_a_job_of_another/app.py): what a thread of a pool does once its worker has ended.
- [More ways to be called](projects/35_more_ways_to_be_called/app.py): classes made in a request, SQLite, Pydantic, anyio, exit stacks, coroutines moved by hand, eager loops.
- [Secrets shown](projects/36_secrets_shown/app.py): in a key of a dict, after a line end, in a cookie, in a field after another name (set `unchanged`: the app reads the dashboard itself).
- [Between requests](projects/37_between_requests/app.py): a future finished by another request, thirty `def` that wait for each other.
- [Objects in queues](projects/38_objects_in_queues/app.py): destroyed after the request, and not looked at (set `unchanged`).
- [Queues under a middleware](projects/39_queues_under_a_middleware/app.py): the tasks and threads of the framework are not workers.
