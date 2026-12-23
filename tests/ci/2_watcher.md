# Block 2: the watcher

**The question:** is every request for a route of the app caught once, and is the app left unchanged?

```
request  ->  OpenHood  ->  the app's middlewares  ->  the route
```

## What is checked

| Check | Red when |
|---|---|
| Each request is listed | one is missing, listed twice or invented |
| It is described correctly | wrong method, address, route or status |
| The app is not changed | another answer, another error in the server's log |
| Many at once | listed + lost is not the number sent |
| Stop and restart | a request that was listed has disappeared |

## With what

| Set | Content |
|---|---|
| 88 projects | the apps of block 1, every route called |
| Small projects | one per risk: middlewares, `HEAD`, WebSockets, streams, mounted apps... |
| Combinations | routes x methods x endings x middlewares x place of `openhood(app)` |
| Volume | thousands of requests, 1 and 3 workers |

The rules: [SPEC.md](../part_2/SPEC.md). Each test in one line: [TESTED.md](../part_2/TESTED.md).

```bash
python tests/part_2/run.py
```

## Not checked here

What is kept about a request (functions, inputs, outputs), how it is saved, and the pages.
