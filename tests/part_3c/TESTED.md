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

# The API page

## The list (test_api_list.py)

- an app with tags, summaries, a deprecated, a hidden and a library route: each line shows its method, path, summary, function and file: projects/12_documented
- the same app: groups in the order of the tags, with description and count, "No tag" last: projects/12_documented
- an app without any tag: no heading "No tag": projects/06_same_path
- a deprecated and a hidden route: they say so: projects/12_documented
- the filter with a path, a method, a tag, a file, a summary, in any case: only the routes that match, all of them again when it is empty: projects/12_documented
- the filter with the name of a model, then with nothing that exists: only that schema, "Nothing matches.": projects/12_documented
- a click on a route: it opens and closes the other one, a second click closes it: projects/12_documented
- a route with a long description and several answers: all are in its documentation: projects/12_documented
- Example Value and Schema: one or the other: projects/12_documented
- a model that contains itself: its fields open again and again: projects/12_documented
- a model of 120 fields: Show N more, then Show less: projects/12_documented
- a list that was scrolled, with an open route, when requests come: nothing moves: projects/04_many_routes
- 300 routes: all are listed, and the last one opens: projects/04_many_routes
- an app without a route: "Nothing matches.": projects/03_no_route
- an app whose OpenAPI document fails: the page says why, and a route still runs: projects/15_broken_document
- paths with HTML, emoji, Arabic, quotes, 300 characters: they open and are shown as written: projects/05_strange_texts
- five methods: each has its colour: projects/06_same_path

## The form (test_api_form.py)

The app says what it received: that is what is compared with what was typed.

- a parameter with limits, a header, a cookie: place, type, limits, description, required: projects/13_forms
- parameters with a default: the field starts with it: projects/13_forms
- enum and bool, required, with a default, optional: a list to choose from, with an empty choice when it is not required: projects/13_forms
- a route without parameter, and a WebSocket: "No parameters", and no ▶: projects/13_forms
- tokens, passwords, API key: hidden while typed: projects/13_forms
- accents, emoji, Arabic, spaces, signs of an address, quotes, HTML, 10,000 characters: received as typed: projects/13_forms
- a text, a list separated by commas, an enum, empty fields: received with the right types: projects/13_forms
- an empty optional field: it is not sent: projects/13_forms
- the parameters of a path, with / and strange signs: projects/13_forms
- a header and a cookie: projects/13_forms
- Bearer, OAuth, basic, API key: projects/13_forms
- the example of a JSON body, made from the schema or given by the app: it can be sent as it is: projects/13_forms
- a JSON body with a big number and 6.0, sent with Ctrl + Enter and ⌘ + Enter: received as typed: projects/13_forms
- the fields of a form: projects/13_forms
- a file with every byte, an empty file, two files: received byte by byte, with their names: projects/13_forms
- an empty required field of a query, a form, a file: "NAME is required", nothing is sent: projects/13_forms
- a wrong JSON body: the page says why, nothing is sent: projects/13_forms
- a text where a number is asked: it is sent, and the app answers 422: projects/13_forms
- what was typed, after another route, another page, a request from elsewhere, a run: it is still there: projects/13_forms
- a run from the form: it is in the page Runs: projects/13_forms

## Running (test_api_run.py)

- a JSON answer: laid out, with the same values: projects/16_answers
- an answer with 6.0 and a number of 20 digits: the same numbers: projects/16_answers
- a text, HTML, a stream: shown as they are, never run: projects/16_answers
- 204, a redirection, an image: "No body", or a description: projects/16_answers
- an answer of 1 MB: shown whole, or it says that it is cut, and the page stays usable: projects/16_answers
- a big JSON answer: the page stays usable: projects/16_answers
- a middleware that refuses: its answer is shown: projects/16_answers
- an error whose text is HTML: shown under the answer: projects/16_answers
- answers 200, 307, 403, 500: each has its colour: projects/16_answers
- a route that waits: "running" on its cards, then it ends: projects/14_graph
- a function that is running: a orange outline: projects/14_graph
- Stop during a run: "Stopped", and the route is "not finished": projects/14_graph
- runs one after the other: each replaces the graph, nothing of the one before is counted: projects/14_graph
- a run stopped, then another one started at once: only the last one is on the graph: projects/14_graph
- a quick route run while a slow one runs: only the quick one is on the graph: projects/14_graph
- a path with three methods: each runs its own function: projects/06_same_path
- 20 requests from elsewhere during a run: nothing of them on the graph: projects/14_graph
- two pages open on one app: each has its own run and graph: projects/14_graph
- a graph, when other requests come and when another page is opened: it stays: projects/14_graph
- 9 very fast clicks on ▶: the page still works: projects/14_graph
- a route that waits 1 s: the time of the answer is at least 1 s: projects/02_pace
- the app is stopped during a run, then comes back: the page says that the connection is lost, then works again: projects/14_graph
- a click on API while the page still waits for its first data: API opens: projects/14_graph

## The graph (test_api_graph.py)

- 8 routes (one function, two, repeated, recursion, two functions that call each other, generator, outside calls, handled error): every function, its order, who called whom: projects/14_graph
- functions that ran 2 to 1,000 times: "N ×": projects/14_graph
- a route that answers 418: its card has the status and the time of the answer: projects/14_graph
- outside calls: only the function that made them says External: projects/14_graph
- a function called by pydantic: a box for the library between the two: projects/14_graph
- a background task: it is on the graph: projects/14_graph
- asyncio.gather and threads: functions that overlap share a number: projects/14_graph
- a route that fails: red outlines on what failed, green on the rest, pink route, blue functions: projects/14_graph
- callers on the left, and no card over another: projects/14_graph
- 200 and 1,000 different functions: all there, none over another, all in sight: projects/14_graph
- drag, wheel, +, − and the whole graph: projects/14_graph
- a click on a card: its panel opens and only its links stand out, a click beside closes it: projects/14_graph
- ‹ and API: the documentation of the route again: projects/14_graph

## The panel (test_api_panel.py)

The code and the line numbers are compared with the file of the project.

- a method: title, file, lines, code, counts, returned value, ×: projects/14_graph
- a handled error and a recursion: only the lines that ran are green: projects/14_graph
- an error raised, an error handled with its line: projects/14_graph
- a generator of 5 items: Yielded, 5 items: projects/14_graph
- a function called twice: a button for each call, which changes the whole panel: projects/14_graph
- a function called 100 times: 60 buttons: projects/14_graph
- outside calls: address, line, what was sent and what came back: projects/14_graph
- the pointer on a variable: its value after this line: projects/14_graph
- a loop of 5 and of 50 passes: a button for each (20 at most), the last one shown: projects/14_graph
- the pointer on a call that worked, that failed, and on a line that made 4 calls: received, returned, raised: projects/14_graph
- a click on a call: that very call; ‹: the panel before: projects/14_graph
- ‹ after a click on a recursive call: the call that was shown before: projects/14_graph
- the box of a value: it stays under the pointer, and closes when it leaves: projects/14_graph
- the box of a value, in three windows: never outside: projects/14_graph
- the time of the run and of the function: projects/14_graph
- values with HTML, emoji, Arabic, and 10,000 characters: as written, or with the number of missing characters: projects/16_answers
- a new run after a panel was open: the panel shows the new run: projects/14_graph

## It fits (test_api_fit.py)

Windows of 1024 x 768, 1440 x 900 and 2560 x 1440, light and dark: everything is there, no text over another, a cut text is whole under the pointer.

- the list and the documentation of a route: projects/12_documented
- the fields of a route and a JSON body: big enough, and can be reached: projects/13_forms
- the graph, the answer and the buttons: projects/14_graph
- the panel with all its parts: projects/14_graph
- a window that changes size: projects/14_graph
- a path of 300 characters: projects/05_strange_texts
