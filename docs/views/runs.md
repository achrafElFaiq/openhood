# Runs view

Every call made to the app is saved: those started from the API view, and plain HTTP calls (browser, curl, front end, tests).

You get one row per call. Opening a row shows what happened in it.

---

## 1. Top bar
- **Title:** Runs.
- **Filters** (one at a time):
  | Filter | Keeps |
  |---|---|
  | All N | every run (N = the total) |
  | New | runs that taught something the code didn't say (see "New" below) |
  | Errors | status ≥ 400, or any error raised (handled or not) |
  | External | runs that reached the network |
- **Route dropdown:** "All routes", or one route, written `METHOD /path (number of runs)`.
- **Live updates:** new runs appear at the top by themselves, checked every 1.5 s while the page is visible.

---

## 2. Table
| Column | Content |
|---|---|
| Time | `HH:MM:SS` for today, else `18 Dec, HH:MM` |
| Route | method tag + route path (hover: the real path with its values) |
| Input | one word for what it received (see labels). Hover: the input itself |
| Status | the code, coloured (2xx green, 3xx blue, 4xx orange, 5xx red) |
| Returned | one word for what it gave back, or "Stopped" if it was stopped from the dashboard or if the caller left before the end. Hover: the output |
| Errors | pills with the error classes (e.g. `KeyError`, `HTTPException 409`). Red = at least one wasn't handled, grey = all were handled. 2 shown, the rest on hover |
| External calls | yellow pills `address × count`. 2 shown, the rest on hover |
| Run time | the total time of the request |

### Labels (Input / Returned)
- **Your class** (purple) when there is one, e.g. `ChatRequest`, `ChatResponse`, or a list of it.
- **Otherwise one word:**
  - JSON, List, Text, Number, Boolean;
  - Form, File, Image, Page, Stream, Redirect;
  - Parameters, Headers, Messages (WebSocket), Data;
  - Validation error, Nothing;
  - or a media type such as `audio/mpeg`.

### At the bottom of the table
- "No runs." / "Runs are not saved." / "Runs are not saved: reason".
- **Older runs:** loads the next 100.
- The path of the database file.
- Up to 10,000 runs are kept. Older ones are deleted.

---

## 3. An opened run
Clicking a row opens an area under it. Clicking the row again closes it.

There is a menu of tabs. A tab with nothing in it is greyed out.

| Tab | Content |
|---|---|
| Input | the path values, the query, and the body, as coloured JSON. Just the body when that's all there is |
| Returned | what the route sent back, as coloured JSON |
| Errors (N) | one row per error: the class, the first line of its message, and **Handled** / **Not handled** / **Sent as answer**. Clicking a row shows the full message, the line of code, the function it was raised in, and the function that handled it |
| External calls (N) | one row per address: the address, the function that called it, and `× times` |
| Execution graph (N) | the run's graph (see 4) |
| New (N) | what this run taught that wasn't known before (see 5) |

---

## 4. Execution graph
- **The same graph as the API view.** It is rebuilt from the saved run with the same code, so the cards, numbers, places, External tags, library boxes and colours are identical to what was drawn live.
- **Moving around:**
  - Drag to move.
  - **Ctrl/Cmd + wheel**, or a pinch, zooms. The wheel alone scrolls the page.
  - −, +, ⛶ buttons.
- **Clicking a function card** opens a panel on the right of the graph, in the same area.
  - Clicking the same card again, the ×, or the empty background closes it.
- **The panel is the same as the API function panel** (see `api.md` §3):
  - Execution card, with the call picker;
  - Code card: lines that ran, variables with their values per line, calls in violet, library tags;
  - External calls card, with Sent / Received;
  - Returned / Raised / Yielded.
  - Clicking a violet call opens that function on that exact call.
- **Header:** `name()`, then `Run at HH:MM:SS · file:lines`. The dot is red if that call ended with an error.
- **Runs saved before 18 Dec 2026** have the code and the lines that ran, but no values per line, no call lines and no sent/received content.

---

## 5. "New": what a run taught
- It shows facts the code didn't state, the first time they are seen.
- Each row reads: **who** · **verb** · **what**.
- **Who:**
  - the function (`retrieve()`);
  - or the route (`POST /chat`).
- **Verbs:**
  | Verb | Meaning |
  |---|---|
  | receives | a field or argument, and the kind of value it held |
  | returns | the shape of what came back (`returns (404)` for a status ≥ 300) |
  | refuses | a field the validation rejected |
  | fails with | an error class it raised |
  | handles | an error class it caught |
  | calls outside | a network address |
  | calls | another of your functions |
- **Kinds of value:**
  - text, number, true or false, null;
  - object, empty object, list of X;
  - "sometimes missing", "missing".
- **Grouping:**
  - Paths inside a value are written like `body.thread_id` or `item answer`.
  - More than 6 items from one function and verb are folded into "N fields" or "N errors"; a click shows them.
