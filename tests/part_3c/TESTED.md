# What the tests of the Overview check

Each line: the project, what is checked, where it is.

## The numbers (test_overview_numbers.py)

- a shop with a title, a version, a summary and a description: all four are written, and the tab of the browser holds the name of the project: projects/01_shop
- an app with every kind of failure: the six numbers are those of the 24 requests sent: projects/09_failures
- the same app: the routes are sorted by failures, then runs, then never run, each with its own numbers: projects/09_failures
- the same app: each route shows the status of its last run: projects/09_failures
- the same app: a route never run says so and has only the button API: projects/09_failures
- the same app, with 8 kinds of errors: the 6 most frequent are listed with their route and count, and all 8 are counted: projects/09_failures
- an app that calls 8 outside addresses: the 6 most called are listed, and all 8 are counted: projects/10_outside
- the same app, with an address called by two functions and two routes: they are named under the pointer: projects/10_outside
- an app whose runs last 0, 1 and 2 seconds: the median is between what the route waits and what the client waited, also with an even number of runs: projects/02_pace
- a route with 40 runs, some failed: one bar for each of the last 36, red when it failed: projects/02_pace
- a shop with functions and an outside call: New lists what is done for the first time, newest first, 8 at most, and a second identical request adds nothing: projects/01_shop
- an app with a redirect, an error caught, a client that leaves, no answer, an error after the answer: only the last two are failures: projects/09_failures
- a route that never ends, run and stopped from the dashboard: it is not a failure: projects/09_failures
- a path with five methods, and an app with four kinds of status: each has the colour of the spec: projects/06_same_path, projects/09_failures
- an app with many short runs: every duration is written as in the spec: projects/09_failures

## The clicks (test_overview_clicks.py)

- a shop with a parameter in a path and one path with two methods: API opens the page API on this route: projects/01_shop
- the same shop: Map opens the page Map on this route: projects/01_shop
- the same shop: Runs opens the page Runs with only the runs of this route: projects/01_shop
- the same shop: a line of Errors opens the runs with errors of its route, for a status and for a class of error: projects/01_shop
- the same shop: All of Errors opens the runs with errors of all routes: projects/01_shop
- the same shop, with two outside addresses: a line of External and its All open the runs with outside calls: projects/01_shop
- a route called 4 times, the first one slower: a line of New opens the first run, on its route: projects/02_pace
- the same shop: All of New opens the runs that did something new: projects/01_shop
- a route called 151 times, the first one slower: its dot opens it, in sight, though it is not in the first 100: projects/02_pace
- the same shop: everything is clicked one, two and three times at once, in a mixed order, without an error in the console: projects/01_shop

## The chart (test_overview_chart.py)

- 10 runs, 9 of one second, one failed: one dot each, red for the failed one, with its time, duration and status under the pointer: projects/02_pace
- runs of very different durations: the longest is the highest, and all are in the chart: projects/02_pace
- 10 runs spread over 10 seconds: plus, minus and "all the runs" change the period, never past all the runs: projects/02_pace
- the same runs: the wheel zooms around the pointer: projects/02_pace
- the same runs: a drag goes earlier or later, never past the first or the last run: projects/02_pace
- 8 runs: a drag that ends on a dot does not open it: projects/02_pace
- 8 runs, then new ones: a period that was chosen stays, and the whole period follows: projects/02_pace
- a run that comes in while the chart is dragged: the drag goes on, then the run is counted: projects/02_pace
- the same 10 runs: the chart is drawn again when the window gets wider or narrower: projects/02_pace
- a last run shorter than the others: its dot is not under the buttons of the chart: projects/02_pace

## By itself (test_overview_live.py)

- a shop without a run: each part says that it is empty, and the first request fills the page: projects/01_shop
- a shop where a route starts failing: it goes to the top, and its error is listed: projects/01_shop
- a shop that gets 200 requests, 40 at the same time: each is counted once, on its route: projects/01_shop
- an app open in two pages: both follow, and zoom, theme and page of one change nothing in the other: projects/02_pace
- an app with a function called 6,000 times: the warning says why, and stays open when a run comes: projects/11_warnings
- an app with 300 routes: all are in the list, and it stays where it was scrolled when a run comes: projects/04_many_routes
- a shop that is stopped while its page is open: the page keeps what it showed: projects/01_shop
- the same shop, started again at the same address: the page follows again: projects/01_shop
- an app without any new request, 5 minutes, 3 hours and 2 days later: "5 min ago" stays true everywhere: projects/02_pace
- a run seen 2 days later: its day is shown with its time: projects/02_pace

## The special cases (test_overview_special.py)

- an app without a route: it says "0 of 0" and "No routes.": projects/03_no_route
- an app with one run: one whole dot in the chart: projects/02_pace
- an app with one run: no text of the page is over another: projects/02_pace
- 10 runs at the same time: every dot is in the chart: projects/02_pace
- an app whose route is removed between two starts: its runs are still counted, and it is not in the list: projects/08_changing_routes
- a path with two methods: two lines, each with its own numbers: projects/06_same_path
- an app with a WebSocket route and a mounted app: their runs are counted, and WEBSOCKET is violet: projects/07_mounted_and_websocket
- 3,500 runs, then one more: all are counted, and the chart has the last 3,000: projects/02_pace
- titles, paths and errors made of HTML, quotes, emoji, Arabic and 10,000 characters: shown as written, and never run: projects/05_strange_texts
- returned keys with HTML, a dot or a space: shown as written in New: projects/05_strange_texts
- routes with strange paths: their buttons API, Map and Runs open the right route: projects/05_strange_texts

## It fits (test_overview_fit.py)

Windows of 1024 x 768, 1440 x 900 and 2560 x 1440, light and dark.

- a shop with errors and outside calls: no text is over another, and nothing is out of the window: projects/01_shop
- the same shop: every button and every line can be reached and clicked: projects/01_shop
- the same shop: a text that is cut is whole under the pointer: projects/01_shop
- a title and a path of 300 characters: they push nothing out of the page: projects/05_strange_texts
- the same texts: when they are cut, they are whole under the pointer: projects/05_strange_texts
- the same shop, in three windows: every run has its dot in the chart: projects/01_shop
- the same shop, in a window that changes size 10 times: it still fits: projects/01_shop

## The top bar (test_overview_top_bar.py)

- a shop: each tab opens its page and is the only one marked as open: projects/01_shop
- a shop on a light and on a dark system: the first theme is that of the system, and the one chosen is kept after a reload and for the next visit: projects/01_shop
- a shop with two runs: Compare is there only after they were compared, and its × closes it: projects/01_shop
