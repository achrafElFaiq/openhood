# Runs, and Compare

Every request the app received, the last ended first: a long request comes at the top when it ends. Open one to read what came in, what went out, its errors, its outside calls and its graph. Compare two of them side by side.

## User stories

| | As a developer | I expect |
|---|---|---|
| 1 | My front end gets an error | I find the request at the top, and see why it failed, without sending it again |
| 2 | I look for one kind of request | I filter by route, errors, outside calls, or what is new |
| 3 | A request worked yesterday and fails today | I put both graphs one above the other and see where they part |
| 4 | I leave the page open | new requests come at the top, and what I am reading does not move |

## The list

| Column | Shows |
|---|---|
| **Time** | When it started. With the day when it is not today |
| **Route** | Method and path of the route. Under the pointer: the path as called |
| **Input** | The kind of data: the name of the model (`Order`), or a word (`JSON`, `Form`, `File`, `Parameters`...). Under the pointer: the data |
| **Status** | The status. `–` without an answer |
| **Returned** | As **Input**. `Stopped` when the run was stopped from the dashboard, or its client left while the app was sending or waiting for data. A function that goes on without looking at its client is not told: its run is complete |
| **Errors** | The classes of the errors. Red: at least one was not handled by a function, an `HTTPException` too. Grey: all were. One class, then how many others: `ValueError` `+4`. One that was not handled comes first. Under the pointer: all of them |
| **External calls** | An address and how many calls, then how many other addresses: `+4`. The most called first, then the first called. Under the pointer: all of them |
| **Run time** | How long it took |

| You click | You get |
|---|---|
| **All** | Every run. The number is the number of runs |
| **New** | The runs that did something for the first time |
| **Errors** | The runs with a status of 400 or more, or with any error, also a handled one |
| **External** | The runs that called an outside address |
| **All routes** | The list of the routes that have runs, with how many each. Choose one: only its runs. The filters add up |
| Outside this list, or Escape | It closes, nothing changes |
| **Older runs** | 100 more, under the others. It is there only while there are more |
| A line | The run opens under it. Again: it closes. Several can be open |

`No runs.` when nothing matches.

## An open run

Tabs, with how many things each holds. A tab with 0 cannot be clicked. **Input** is open first.

| Tab | Shows |
|---|---|
| **Input** | The values of the path, the query and the body, as they were sent, also a wrong JSON. A form with files, or a body that is not text: its size and type. `Nothing` without any |
| **Returned** | What was answered, JSON laid out. `Nothing` without a body |
| **Errors** | Each error: class, message, and `Not handled`, `Handled` or `Sent as answer`. Click one: the whole message, the line, where it was raised, where it was handled |
| **External calls** | Each address, the function that called it, how many times |
| **Execution graph** | The graph of the run, exactly as the API page draws it: same cards, numbers, colours, links |
| **New** | What this run did for the first time, and that the code does not already say: `receives`, `returns`, `refuses`, `fails with`, `handles`, `calls outside`, `calls` |

On the graph:

| You do | You get |
|---|---|
| Wheel | The page scrolls |
| Ctrl or ⌘ + wheel, pinch, **+**, **−** | The graph gets bigger or smaller |
| Drag | It moves |
| **⛶** | The whole graph in sight |
| Click a card | Its panel, one at a time on the page, the same as on the API page: execution, code, values, outside calls, returned |
| Click the card again, **×**, or beside the cards | The panel closes |
| Click a call in the code | The panel of that function, on that very call, and its card is the one marked |

## Compare

| You do | You get |
|---|---|
| **Compare** on a run | It becomes **Cancel**; the other runs say **Compare with** |
| **Cancel**, or Escape | As before |
| **Compare with** on another run, or a click on its line | The **Compare** page: both graphs, one above the other, the run picked first on top. Each with its method, route, time, status and duration |
| A card in one half | Its panel, in this half. The other half does not change; each half can have its own |
| Drag, wheel, **+**, **−**, **⛶** in a half | Only this half |
| Another page, then **Compare** in the top bar | The same comparison |
| **×** on the tab | The tab goes away. From the Compare page: the Runs page. From another page: this page stays |

Two runs of different routes, or two with the same content, can be compared.

## Special cases

| Case | Expected |
|---|---|
| No run | `No runs.` The first one shows by itself |
| 250 runs | 100, then 200, then 250 with **Older runs**, each once, and the button goes away |
| New runs while an older run is open, its panel too | They come at the top. The open run, its tab, its panel and the call picked stay |
| New runs while a filter is on | Only those that match show |
| 100 requests at the same moment | All are listed, each once, each with its own content |
| A body of more than 200,000 bytes | The first 200,000, then `… +800,000 bytes`. A shorter one is whole. The page does not get wider |
| 300 requests between two updates of the page | All are listed, each once |
| A filter or a run clicked while the app is stopped | The page stays as it was, with the filter of what it shows |
| A run stopped before its end | `Stopped`, and the functions that did not finish say so |
| A run whose route or function is no longer in the code | It still opens. The panel shows the values, without the code |
| A secret (`password`, `token`...) | `•••`, everywhere |
