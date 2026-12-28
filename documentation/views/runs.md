# Runs

The Runs view lists every request your app received, newest first. Open a run to see its input, its answer, its errors, its outside calls and its execution graph, or compare two runs side by side.

![](../assets/shots/runs-light.png#only-light){ .shot }
![](../assets/shots/runs-dark.png#only-dark){ .shot }

Requests from the dashboard and from anywhere else (browser, `curl`, front end) are all saved. New ones appear at the top by themselves.

## Find a run

| Filter | Keeps |
|---|---|
| **All** | Every run. |
| **New** | Runs that showed something [for the first time](#new). |
| **Errors** | Runs with a status of 400 or more, or with any error, even a handled one. |
| **External** | Runs that called an outside address. |

**All routes** narrows the list to one route. **Older runs**, at the bottom, loads 100 more.

## Read a row

| Column | Shows |
|---|---|
| Input, Returned | The kind of data: your model's name in purple (`Order`, `Receipt`), or a word such as JSON, Form, File, Stream, Validation error. Hover to see the data. |
| Errors | The first error, then how many others: `ValueError +4`. One that was not handled comes first, in red. Handled ones are grey. Hover to see them all. |
| External calls | The first address and how many calls, then how many other addresses. Hover to see them all. |
| Returned "Stopped" | The run was stopped from the dashboard, or the client left before the end. |

## Open a run

Click a row. Tabs show:

| Tab | Shows |
|---|---|
| **Input** | Path values, query and body. |
| **Returned** | What the route answered. |
| **Errors** | Each error: handled, not handled, or sent as the answer. Click one to see the message, the line, where it was raised and where it was handled. |
| **External calls** | Each address, and the function that called it. |
| **Execution graph** | The graph of this run, as drawn in the [API view](api.md#execution-graph). Click a card for its panel: code, values, outside calls. |
| **New** | What this run showed for the first time. |

![](../assets/shots/runs-graph-light.png#only-light){ .shot }
![](../assets/shots/runs-graph-dark.png#only-dark){ .shot }

In this graph, the wheel scrolls the page. Use **Ctrl** or **⌘** with the wheel, or pinch, to zoom.

## Compare two runs

1. Click **Compare** on the first run.
2. Click **Compare with** on the second.

A **Compare** tab opens with both graphs, one above the other. Click a card in either to see its panel. **×** on the tab closes it.

![](../assets/shots/compare-light.png#only-light){ .shot }
![](../assets/shots/compare-dark.png#only-dark){ .shot }

Here the order that failed with 409 stopped after `find_book()`. The one that failed with 402 went on to `pay()`, which failed.

## New

A run is marked **New** when your code did something it had never done before:

| Shown as | Meaning |
|---|---|
| `receives` | An argument or field held a new kind of value, such as `null` where it was always text. |
| `returns` | A new shape came back, or a new status. |
| `refuses` | Validation rejected a field. |
| `fails with`, `handles` | A new error was raised, or caught. |
| `calls outside` | A new outside address. |
| `calls` | A new call between two of your functions. |

Use it to find what changed after an edit to your code, or what a new kind of input caused.
