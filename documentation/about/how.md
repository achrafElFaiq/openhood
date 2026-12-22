# How it works

This page explains how OpenHood reads your code, follows requests and saves runs, and what it costs per request.

**Reading the code.** At start, OpenHood reads your project's files in the background, finds the app, its routers and routes, and every function they can reach.

**Following requests.** While one of your routes runs, Python's own monitoring (`sys.monitoring`, Python 3.12+) reports each of your functions as it starts and ends, and the lines it runs.
Library code is skipped, which keeps the cost low.

**Outside calls.** Network connections used during a request are noted with their address, and what was sent and received.

**Saving.** Each finished request is written to a SQLite file by one background thread, so your request never waits for the disk.

**The dashboard.** A small server on its own port, in the same process. It reads that file and what is in memory.

## What it costs

Measured on one machine, per request:

| Request | Without | With |
|---|---|---|
| No function calls | 0.29 ms | 0.56 ms |
| 100 calls | 0.37 ms | 2.8 ms |
| 1,000 calls | 1.1 ms | 23 ms |
| Waiting 50 ms on a database or API | 53 ms | 56 ms |

Requests that mostly wait on databases and APIs, as most do, barely change. Requests that run heavy Python loops get much slower.
