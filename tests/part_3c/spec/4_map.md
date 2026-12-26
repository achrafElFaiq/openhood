# Map

What the route has done so far, from all its runs together: every function that ran at least once, every call between them, once each. What never ran is not on it, and nothing is guessed from the code.

## User stories

| | As a developer | I expect |
|---|---|---|
| 1 | I discover a project | I see the paths a route really takes, error branches included |
| 2 | I look at a function | how often it runs, how long it takes, what it receives and returns, what it raises |
| 3 | I send a new kind of request | the path it takes is added |
| 4 | I change a function | the calls its old code made leave the map, and come back only when the new code makes them |

## The routes, on the left

All the routes of the app, grouped as on the API page. Click one: its map. The page opens on the route last opened on the API page; without one, on the first of the list that has runs. A route without runs says `No runs.`

## The map

| On it | Means |
|---|---|
| Pink card | The route |
| Card | A function, `load()`, and in how many runs of this route it ran: `12 runs`. Under the pointer: its full name and its file |
| Red tag | An error class it raised at least once. `+2`: two more. Under the pointer: all of them |
| Yellow tag | An outside address it called. `+1`: one more. Under the pointer: all of them |
| Both tags | Side by side, never one over the other. A long name ends with `…`; the `+2` stays in sight |
| **library** box | Functions called through this library |
| Arrow | A call. Back to the left, or to itself: recursion, or two functions calling each other |

No card over another, and no card over a tag of another. The whole map is in sight when the page opens.

| You do | You get |
|---|---|
| Wheel, **+**, **−** | Bigger or smaller |
| Drag beside the cards | It moves |
| **⛶** | The whole map in sight |
| Click a card of a function | Its panel. Again, **×**, or beside the cards: it closes |

## The panel of a function

For this route alone: its runs, not those of other routes.

| Part | Shows |
|---|---|
| **Calls**, **Raised**, **Median time**, **Last call** | How many calls, how many raised an error, half of them took less, how long ago |
| **Time** | One bar for each of the last 60 calls, higher when longer, red when it raised. Click one: this run on the Runs page, on this call |
| **Receives** | Each argument, and every kind of value it held: `text · null`. `null` for a None. One with fields says how many, those inside others too; click it to read them |
| **Returns** | The same, for what it returned: `nothing` for a None, and the fields of an object directly. `stream` for a generator |
| **Calls**, **Called by** | Its neighbours. Click one that is on the map: its panel |
| **External calls** | Each address, and how many calls |
| **Errors** | Each error, how many times, and `handled`, `not handled` or `sent as answer`. Click one: its message, its line, where it was handled |
| **Last calls** | The latest 20: when, and how long or which error. Click one: this run on the Runs page, on this call |

A long list shows 5 lines. **All** shows the rest, **Less** hides it. A part with nothing in it is not there.

## It follows

A new run adds its functions and its calls, and the numbers grow, by themselves. The route picked, the panel, what is unfolded in it, the zoom and the place of the map stay.

## Special cases

| Case | Expected |
|---|---|
| No run at all | The routes, and `No runs.` The first run draws the map by itself |
| Two routes that use the same function | It is on both maps, each with its own numbers |
| A function called 100 times in one run | `1 run`; 100 in **Calls** |
| Recursion, and two functions calling each other | One card each, and arrows that go back, whole |
| 200 functions | All on the map, none over another |
| Two functions with the same name in two files | Two cards |
| A function removed from the code | It leaves the map, with those that only it led to |
| A function renamed | The new name, once it ran |
| Two functions with the same name, both called by a third | Each line of **Calls** opens its own |
| A route clicked while the app is stopped | The map stays as it was, with its route |
| 50 requests at the same moment | The numbers are right once they are all in |
