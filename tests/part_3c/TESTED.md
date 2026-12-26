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
- 5 outside addresses called once each: listed in the order of the calls: projects/17_every_kind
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
- an answer of 200,000 bytes and one of 1,000,000: only the second says how many bytes are shown, out of how many: projects/17_every_kind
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
- the app is stopped during a run, then comes back: the page says that the connection is lost, no card stays "running", then it works again: projects/14_graph
- the app is stopped during a run: the card of the route says "not finished": projects/14_graph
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
- a function called 150 times: 60 buttons, "of 150"; one called twice does not say it: projects/14_graph
- outside calls: address, line, what was sent and what came back: projects/14_graph
- the pointer on a variable: its value after this line: projects/14_graph
- a loop of 5 passes: a button for each, the last one shown; of 50 passes: "first 20 passes", the 20th shown: projects/14_graph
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

# The page Runs

## The list (test_runs_list.py)

- an app with 13 runs of every kind: newest first, with method, route, status, kind of input and of answer: projects/17_every_kind
- the same runs: the data and the path as called are under the pointer: projects/17_every_kind
- a run that failed, one that handled its error, one with 5 classes of errors: red, grey, one name and +4: projects/17_every_kind
- runs that called 1 and 5 outside addresses: the first called, its number of calls, and +4: projects/17_every_kind
- a run of 1 s: its time and its duration: projects/02_pace
- a run seen two days later, after a reload and on a page that stayed open: it shows its day: projects/02_pace
- the filters All, Errors, External: only their runs: projects/17_every_kind
- the same failing requests several times: New keeps the first of each: projects/17_every_kind
- the list of the routes: only those that ran, with how many runs; choosing one; it adds up with the filters: projects/17_every_kind
- the list of the routes closed with Escape and with a click outside: nothing changes: projects/17_every_kind
- two runs open at the same time, each closed by a second click: projects/17_every_kind
- an app without any run: "No runs.", then the first one shows by itself: projects/02_pace
- 300 requests between two updates of the page: all listed, each once: projects/17_every_kind
- 250 runs: 100, 200, 250 with Older runs, each once, then no button: projects/17_every_kind
- exactly 100 runs: no button Older runs: projects/17_every_kind
- 1,050 runs, with new ones between two clicks on Older runs: each once, in order: projects/17_every_kind
- 120 runs of one route among 240: Older runs gives this route only: projects/17_every_kind
- 100 requests at the same moment: each once, with its own content: projects/17_every_kind
- a long run that ends after shorter ones: it comes at the top: projects/17_every_kind
- a run stopped from the API page: "–" and "Stopped": projects/17_every_kind
- a client that leaves during a stream: "Stopped"; during a function that goes on: a complete run: projects/17_every_kind

## An open run (test_runs_open.py)

What each tab says is compared with what the test sent and with what the app does.

- a JSON body: Input is open first and holds it: projects/17_every_kind
- values in the path and in the query, also a path that holds slashes: projects/17_every_kind
- a wrong JSON body: shown as it was sent: projects/17_every_kind
- bodies of 100,000, 200,000 and 1,000,000 bytes: whole, or the first 200,000 and how many are missing: projects/17_every_kind
- a form, a file, nothing at all: projects/17_every_kind
- a WebSocket: the path is not shown as a body: projects/17_every_kind
- a request refused with 422: what was sent, what was refused, no graph: projects/17_every_kind
- JSON with 6.0 and a number of 20 digits: as sent: projects/17_every_kind
- a text, HTML, a stream, a 500, an image: shown as answered, or described: projects/17_every_kind
- bodies of 100,000 and 1,000,000 characters: whole, or it says that they are cut, and the page does not get wider: projects/17_every_kind
- names and values with HTML, emoji, Arabic, 2,000 letters: as sent, never run: projects/17_every_kind
- an error not handled, handled, sent as an answer, and 5 errors: message, line, where: projects/17_every_kind
- 3 calls to each of 2 outside addresses: address, function, how many: projects/17_every_kind
- the first run of several routes, then the same again: New says what is new, then nothing: projects/17_every_kind
- a run without error nor outside call: these tabs have 0 and can not be clicked: projects/17_every_kind
- a password and tokens sent, passed to functions and returned: hidden everywhere: projects/17_every_kind
- 100 runs of the same moment: each opens on its own content: projects/17_every_kind

## The graph of a run (test_runs_graph.py)

- 11 routes run from the API page: the same cards, numbers, times, links and colours on the page Runs: projects/14_graph
- 200 functions: all are there, none at the place of another: projects/14_graph
- a run that was stopped: what did not finish says so: projects/14_graph
- the wheel scrolls the page; with Ctrl or ⌘ it zooms: projects/14_graph
- +, −, drag, the whole graph: projects/14_graph
- a card: its panel with the code, the lines that ran, each call, the values: projects/14_graph
- the panel says the time, the file and the lines, as on the API page: projects/14_graph
- the three ways to close a panel: projects/14_graph
- a click on a call in the code: that very call, and its card is marked: projects/14_graph
- a loop, an error, an outside call in the panel: projects/14_graph
- two open runs: each has its own graph: projects/14_graph

## While the app lives (test_runs_live.py)

- 10 new runs while a run is open with its panel on the second call: they come at the top, all the rest stays: projects/14_graph
- new runs while the list is scrolled: the line that is read does not move: projects/14_graph
- new runs while a filter and a route are chosen: only those that match: projects/14_graph
- a new run while the list of the routes is open: it stays open: projects/14_graph
- two pages: both follow, each with its own filter and open run: projects/14_graph
- another page, then Runs again: the filter and the open run are still there: projects/14_graph
- the app stops: the list and the open run stay; it comes back: the list goes on: projects/14_graph
- filters and a run clicked while the app is stopped: the page stays as it was, with its filter; it comes back: they work again: projects/14_graph
- a run whose route and functions were removed from the code: it opens, with what was returned and received: projects/18_changing_code

## They fit (test_runs_fit.py)

Windows of 1024 x 768, 1440 x 900 and 2560 x 1440, light and dark: everything is there, no text over another, a cut text is whole under the pointer.

- the list, its buttons, the list of the routes: projects/17_every_kind
- a name of an error or an address and "+4": they can be read, `ValueError` in full: projects/17_every_kind
- long values, an error, an outside call: projects/17_every_kind
- the graph and the panel of a run: projects/17_every_kind
- a comparison with both panels open, and after the window changed size: projects/17_every_kind

# The page Compare (test_compare_pages.py)

- picking a run, then Cancel and Escape: as before: projects/14_graph
- the second run picked with a click on its line, or found with a filter: projects/14_graph
- a failed run and a good one: each half has the head, the graph and the colours of its run: projects/14_graph
- two runs of the same route: each keeps its own values: projects/14_graph
- two runs with the same content: projects/14_graph
- the same two runs the other way round: projects/14_graph
- a panel in each half, a click on a call: the other half does not change: projects/14_graph
- drag, wheel, +, −, whole graph in one half, then in the other: only this half moves: projects/14_graph
- each other page, then Compare: the same comparison: projects/14_graph
- × on the page Compare and from another page: the tab goes away, the page Runs: projects/14_graph
- new runs while a run is picked, and while two are compared: nothing changes, and another page compares nothing: projects/14_graph
- a refused run, without function, and a good one: projects/17_every_kind
- a run that was open before a comparison: it is still open after it: projects/14_graph

# The page Map

## The routes and the map (test_map_page.py)

- three tags and routes without a tag: the routes are grouped as on the API page: projects/12_documented
- the map opens on the first route that has runs, or on the route last opened on the API page: projects/19_paths
- a route without runs, then one with runs: `No runs.`, then its map: projects/19_paths
- an app without any route: an empty page, no error: projects/03_no_route
- one function, calls, a loop, recursion, two functions calling each other, a generator, an outside call, a handled error, a library, calls at the same time: the cards and the arrows, once each: projects/14_graph
- a method called through a library: its full name and its file under the pointer: projects/14_graph
- a background task: its function is on the map: projects/14_graph
- the route is pink, a function is blue: projects/14_graph
- recursion and two functions calling each other: arrows that go back, whole: projects/14_graph
- requests that take different paths: all the paths together, and the number of runs of each function: projects/19_paths
- a function called 100 times in one run: `1 run`, 100 calls: projects/14_graph
- a function used by two routes: its own numbers on each map: projects/19_paths
- two functions with the same name in two files: two cards, each with its file: projects/19_paths
- one error class, then three: the red tag and its `+2`, all of them under the pointer: projects/19_paths
- one outside address, then two: the yellow tag and its `+1`: projects/19_paths
- six functions with two tags each: no tag under another card: projects/19_paths
- 200 functions: all there, none over another: projects/14_graph

## The panel of a function (test_map_panel.py)

- calls that failed and calls that did not: the four numbers: projects/19_paths
- the four numbers have the same size and colour: projects/19_paths
- three calls of known times: the median: projects/19_paths
- minutes, hours and days go by without a request: `Last call` gets older: projects/19_paths
- a short call, a long one, a failed one: the bars: projects/19_paths
- a click on a bar, and on one of the last calls: this very call on the page Runs: projects/19_paths
- an argument that held a text and nothing: both kinds: projects/19_paths
- arguments with fields: how many, then a click shows them: projects/19_paths
- a generator: `stream`: projects/19_paths
- a function used by two routes: what it returned, and who called it, for this route alone: projects/19_paths
- the neighbours, and a click on one: projects/19_paths
- eight neighbours, eight calls: 5 lines, All, Less: projects/19_paths
- a function without argument, error or outside call: these parts are not there: projects/19_paths
- two outside addresses: how many calls to each: projects/19_paths
- errors not handled, handled, sent as answer: how many, message, line, where handled: projects/19_paths
- the last calls: newest first, when, how long, which error: projects/19_paths
- the three ways to close it, another card, a click on the route: projects/19_paths
- wheel, +, −, whole map, drag: projects/19_paths
- double clicks everywhere, very fast: nothing breaks: projects/19_paths

## While the app lives (test_map_live.py)

- no run, then the first one: the map draws itself: projects/19_paths
- a request that takes a new path, one that fails: new cards, new numbers: projects/19_paths
- runs come in while the map was zoomed and a list unfolded: the route, the panel, the list and the place stay: projects/19_paths
- runs come in while an error and an argument are open: they stay open: projects/19_paths
- another page, then the Map again: the same route: projects/19_paths
- 50 requests at the same moment on three routes: the numbers are right: projects/19_paths
- two pages open: both follow, one does not change the other: projects/19_paths
- the app stops: the map and the panel stay; it comes back: they go on: projects/19_paths
- clicks while the app is stopped: the map and its route stay: projects/19_paths
- two neighbours with the same name: each opens its own panel: projects/19_paths
- an unfolded error stays unfolded when another becomes more frequent: projects/19_paths
- a function removed, renamed, changed to call another one, only moved in its file, or not changed: projects/20_moving_code

## It fits (test_map_fit.py)

Windows of 1024 x 768, 1440 x 900 and 2560 x 1440, light and dark: everything is there, no text over another, a cut text is whole under the pointer.

- the routes, the map and its buttons: projects/19_paths
- the panel with all its parts, unfolded: projects/19_paths
- functions with a red and a yellow tag, also with a long error name: side by side: projects/19_paths
- names that are very long, in Arabic, with HTML: projects/21_strange_functions
- a very long line of code in an error: it can be read to its end: projects/21_strange_functions
- the window changes size: projects/19_paths
- 300 routes: all in the list, each opens: projects/04_many_routes
