# Map

The Map view is a cartography of your app, built from its previous runs. For each route, it combines every run into one graph: every path the route has taken at least once is on the map, including error branches, retries and cache misses. A path that was never taken is not on the map, because nothing is guessed from the code.

The map grows with each request. Each card shows how many runs went through it, so the most common paths stand out.

![](../assets/shots/map-light.png#only-light){ .shot }
![](../assets/shots/map-dark.png#only-dark){ .shot }

## How to read it

Pick a route on the left. Its map shows every function that ran in at least one of its runs, and every call between them, once each.

| On the map | Meaning |
|---|---|
| Card | A function, and in how many runs it ran. |
| Red tag | An error class it raised at least once. `+2`: two more. |
| Yellow tag | An outside address it called. |
| Line going back | Recursion, or two functions calling each other. |

The map updates by itself while requests come in.

!!! note
    To map a path, the route must take it once. Calling a route with different inputs adds the paths they take.

## A function across all runs

Click a card.

![](../assets/shots/map-panel-light.png#only-light){ .shot }
![](../assets/shots/map-panel-dark.png#only-dark){ .shot }

| Part | Shows |
|---|---|
| Tiles | Calls, how many raised, median time, last call. |
| **Time** | One bar per call. Red ones raised. Click one to open that call. |
| **Receives** | Each argument, and every kind of value it held: `text · null`. |
| **Returns** | The shapes it returned. |
| **Calls**, **Called by** | Its neighbours. Click one to go to it. |
| **External calls** | Each address, and how often. |
| **Errors** | Each error, and whether it was handled, not handled, or sent as the answer. |
| **Last calls** | Its recent calls. Click one to open the run, on that call. |

When you change a function, the calls its previous code made leave the map, with the functions only they led to. They come back when the new code makes them.
