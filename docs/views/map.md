# Map view

One map per route: **all the runs of that route, added together**.

Each function appears once. Each link (caller → callee) appears once. A new run only adds what wasn't there yet.

Nothing comes from reading the code: a function is on the map only if it ran at least once.

---

## 1. Left sidebar
- **Title:** Map.
- **All the app's routes**, grouped by first tag, the same as in the API view. Each row shows the method tag, the path, and the file name.
- Clicking a route shows its map. The selected route is highlighted.
- **Which route opens first:**
  1. the last route used in the API view;
  2. else the first route that has runs;
  3. else the first route.

---

## 2. The map

### Cards
| Card | Shows |
|---|---|
| Route | `METHOD /path` |
| Function | `name()` and its total number of runs (`N runs`). Hover: the full name and the file |
| Library box | "library" + package name: calls that went through a library (a black box) |

**Tags on a function card:**
- **External** (yellow): the first address it ever reached, `+N` if there are more. Hover lists them all.
- **Error** (red): the first error class it ever raised, `+N` if there are more. Hover lists them all.

### Links
- Every link seen in any run, from left to right.
- **A link that goes back** (recursion, a loop between functions) curves back into the card's right side.
- **A function that calls itself** gets a small loop on top.
- **Changed code:** if a caller's code changed and a link seen before is no longer possible in the new code, the link is hidden.

### Layout
- The layout is computed (a layered graph layout), not placed by hand:
  - the route is in column 0, and each function sits one column after the furthest function that calls it;
  - the order within each column is chosen for the fewest crossings;
  - cards sit as close as possible to their neighbours;
  - long links go around the cards.

### Live updates
- The map refreshes by itself every 2 s while the page is visible (and you're not dragging).
- A run made from anywhere (API view, curl, front end) shows up.

### Moving around
- Drag to move. The **wheel** zooms. −, +, ⛶ buttons.
- **Empty states:**
  - "No runs." when the route was never called;
  - the map is empty while there's nothing to draw.

---

## 3. Function panel (click a function card)
- Opens on the right, in the same area.
- Clicking the same card again, the ×, or the empty background closes it.
- **Header:**
  - `name()`, with a red dot if it ever raised an error, else blue;
  - `file · N runs`.
- It describes **what this function did across all runs of this route** (unlike the API and Runs panels, which describe one run).

| Tab | Content |
|---|---|
| Input | each argument/field it received, and every kind of value seen (e.g. `text · null`) |
| Returned | the shapes it returned. "Stream" for a generator |
| Errors (N) | each error class: its first line, **Handled** / **Not handled** / **Sent as answer**, and `× count`. Click: the full message, line, raised in, handled in |
| External calls (N) | each address `× count` |
| Calls (N) | your functions it called |
| Called by (N) | the functions (or the route) that called it |
| Last runs (N) | its recent calls: time, route, duration (red if it failed). Click one: its arguments, then what it returned or its error |

**Not in this panel yet:**
- the code view with values per line;
- the Sent / Received content of external calls.

Those exist only per run (API and Runs).
