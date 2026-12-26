# Overview

The state of the app at a glance: how many requests, which ones failed, how long they took, what the app reaches outside, what is new. Everything on it leads to the page with the details.

## User stories

| | As a developer | I expect |
|---|---|---|
| 1 | I open the dashboard | the state of my app on one page, without a click |
| 2 | A route starts failing | it goes to the top of the routes, and its error is listed |
| 3 | I see a number that worries me | one click brings me to the runs behind it |
| 4 | I leave the page open | it stays true, by itself |

## What is on it

**Title.** The `title` and `version` of the app, then its `summary` and `description` on one line.

**Six numbers.**

| Number | Is |
|---|---|
| **Runs** | All the runs that are kept. A run is a request to a route of the app: a request that matches no route is not one, nor is `/docs` or `/openapi.json` |
| **Failed** | Runs with a status of 400 or more, with an error that no function handled, or without an answer. A run stopped from the dashboard, or whose client left, is not a failure |
| **Routes run** | `3 of 8`: the routes the app has now that were called at least once, out of all its routes |
| **Median time** | Half of the runs took less. With an even number of runs, either of the two in the middle. `–` without a run |
| **External** | How many different outside addresses (`host:port`) were called |
| **Last run** | How long ago the last run started (`just now` under a minute, `5 min ago`, `3 h ago`, `2 d ago`), and its status. `–` without a run |

**Routes.** One line for each route the app has now, and their number in the title.
- Order: most failed first, then most runs, then those never run.
- A line: method, path, runs, failed, one bar for each of the last 36 runs (red when it failed), median time, status and time of the last run.
- A route never called says **Never run**, and has no **Map** nor **Runs** button.

**Errors.** What the clients received: one line for each status of 400 or more of a route, and one for each class of error that no function handled, with its status when it has one (`HTTPException 404`). An error handled by an `@app.exception_handler` left the functions: it has both lines. A run without an answer has the line `no answer`. Each with its route and how many times. Most frequent first, 6 at most. The number in the title counts all the lines, shown or not. `No failing runs.` when there is none.

**External.** One line for each outside address: how many calls, in how many runs. Most called first, then the first called, 6 at most; the number in the title counts them all. Under the pointer: the functions that call it, and the routes. `No external calls.` when there is none.

**Run times.** One dot for each run, the last 3,000 at most: across, when it came; up, how long it took, on a scale by tens. Red when it failed.

**New.** The last things the code did for the first time, newest first, 8 at most: `price() returns number`, `load() calls outside api.shop.com:443`, `items() calls load()`. `Nothing new.` when there is none.

**Warnings.** Only when there is a reason, a line under the title: `1 warning`. Click it to read how many runs, and why: functions not followed after 5,000 calls, runs without their functions, runs that could not be saved. It stays open while the page follows.

## You click, you get

| Click | Result |
|---|---|
| **API** on a route | The API page, with this route open |
| **Map** on a route | The Map page, on this route |
| **Runs** on a route | The Runs page, with only the runs of this route |
| A line of **Errors** | The Runs page, with the filter **Errors**, on this route |
| **All** of Errors | The Runs page, with the filter **Errors**, on all routes |
| A line of **External**, or its **All** | The Runs page, with the filter **External** |
| A line of **New** | The Runs page, on its route, with the run that did it first open |
| **All** of New | The Runs page, with the filter **New** |
| A dot | The Runs page, with this run open and in sight, also when it is older than the 100 runs first listed |

## The chart of the run times

| You do | You get |
|---|---|
| Put the pointer on a dot | Its time, how long it took and its status |
| **+** or the wheel up | A shorter period, around the pointer with the wheel, around the middle with **+**. Never shorter than 2 seconds |
| **−** or the wheel down | A longer period, never longer than all the runs |
| Drag, once zoomed | An earlier or a later period, never past the first or the last run. A drag that ends on a dot does not open it. A run that comes in during a drag does not end it |
| **⛶** | All the runs again |
| Resize the window | The chart is drawn again at its new size |

The period stays where it was put when new runs come in.

## Special cases

| Case | Expected |
|---|---|
| No route at all | `Routes run` says `0 of 0`, the list says `No routes.` |
| No run yet | 0, 0, `0 of n`, `–`, 0, `–`; each part says it is empty. The first request fills the page |
| One run only | One dot, in the chart |
| Runs that all came in the same second | Every dot is in the chart |
| 300 routes | All are in the list, which scrolls |
| A route removed from the app since | Its runs count in **Runs** and in the chart; it is not in the list, and not in `Routes run` |
| The same path with two methods | Two lines, each with its own numbers |
| 3,500 runs | **Runs** says `3,500`, the chart has the last 3,000 |
| A path or a title of 300 characters | It does not push anything out of the page |
