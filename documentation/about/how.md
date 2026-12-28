# How it works

This page explains what OpenHood reads at start, how it follows requests and saves runs, and what it costs per request.

**At start.** OpenHood asks the running app for its name, its routes and its OpenAPI document. It does not read your project's files.

**Following requests.** While one of your routes runs, Python's own monitoring (`sys.monitoring`, Python 3.12+) reports each of your functions as it starts and ends, and the lines it runs.
Library code is skipped, which keeps the cost low.

**Outside calls.** Network connections used during a request are noted with their address, and what was sent and received.

**Saving.** Finished requests wait in memory, and one background thread writes them together to a SQLite file. Your request never waits for the disk.

**The dashboard.** A small server on its own port, in the same process. It reads that file and what is in memory.

## What it costs

Measured on one machine, per request, through uvicorn:

| Request | Without | With |
|---|---|---|
| No function calls | 1 ms | 3 ms |
| 100 calls | 1 ms | 5 ms |
| 1,000 calls | 1.5 ms | 37 ms |
| Waiting 50 ms on a database or API | 53 ms | 56 ms |

Requests that mostly wait on databases and APIs, as most do, barely change. Requests that run heavy Python loops get much slower.
