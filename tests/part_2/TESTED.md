# Block 2: what is tested

Every request for a route is listed once, with the right method, path, route and status. Nothing else is listed.

```bash
python tests/part_2/run.py                      # everything: exit code 0 right, 1 red, 2 cannot run
python tests/part_2/run.py --only 05_cors       # one test (--list gives the names)
python tests/part_2/run.py --server hypercorn   # uvicorn (default), uvicorn-uvloop, hypercorn, granian
```

## Sets

- 88 existing projects: every route with right, missing and wrong values, then addresses that are not routes -> [projects](../part_1/projects), [code](call_projects.py)
- One app: 9 kinds of routes x 14 methods and bodies x 13 ways to end (plus 6 for WebSockets) x 8 middleware arrangements x 3 places of `openhood(app)` -> [combinations](combinations), [code](combinations_set.py)
- With and without OpenHood, the visitor receives the same answer; only the `date` header is ignored -> [small projects](own_projects.py), [combinations](combinations_set.py)
- With and without OpenHood, the server logs the same requests and the same errors; only the layers of a traceback may differ -> [small projects](own_projects.py), [combinations](combinations_set.py)
- The checker turns red when a line is removed, doubled, invented or wrong, in the list or in the server's log -> [check_the_checker.py](check_the_checker.py)

## Small projects

- Every HTTP method, usual or not, accepted by one route or by several with the same path -> [01_every_method](projects/01_every_method)
- Legal addresses that are easy to read wrongly: encoded, accented, empty, very long -> [02_odd_addresses](projects/02_odd_addresses)
- Middlewares of every kind that refuse, crash, redirect, change the status, copy the scope or call the route twice -> [03_middlewares](projects/03_middlewares)
- Middlewares that change the path or the method: what was sent is said, with the route that was reached -> [04_rewriting_middlewares](projects/04_rewriting_middlewares)
- The browser's check before a CORS request is listed only when a route accepts OPTIONS there -> [05_cors](projects/05_cors)
- FastAPI, Starlette and routers mounted in each other; static files and plain ASGI functions are not listed -> [06_mounted_apps](projects/06_mounted_apps)
- Apps that answer for one host, or for any host of a domain -> [07_hosts](projects/07_hosts)
- Starlette routes: given to FastAPI(), added, classes with one method per verb, plain ASGI objects -> [08_starlette_routes](projects/08_starlette_routes)
- Every kind of answer: empty, file, part of a file, big, streamed, crashed in the middle, written by hand -> [09_answers](projects/09_answers)
- Bodies: none, empty, big, in pieces, broken, of the wrong type, or that the route never reads -> [10_bodies](projects/10_bodies)
- One connection for many requests, requests sent without waiting, HTTP/1.0, upgrades, malformed HTTP -> [11_connections](projects/11_connections)
- The visitor leaves during the answer, before it, or while sending the body; with and without an http middleware -> [12_visitors_who_leave](projects/12_visitors_who_leave)
- WebSockets: accepted, refused in every way, cut, crashed, in routers and mounted apps -> [13_websockets](projects/13_websockets)
- The app calls itself without the network or with it: each inner request is listed, and so is the one that caused it -> [14_requests_to_itself](projects/14_requests_to_itself)
- Routes, routers, mounted apps and WebSockets added or removed by requests, while the app runs -> [15_routes_while_running](projects/15_routes_while_running)
- The same function, router or app used at several places: each request has the route it was sent to -> [16_one_function_many_routes](projects/16_one_function_many_routes)
- Requests refused by dependencies, turned into answers by error handlers, or that crash -> [17_refusals_and_errors](projects/17_refusals_and_errors)
- The served app is not watched, one of its parts is: only the requests of this part are listed -> [18_only_a_mounted_app_is_watched](projects/18_only_a_mounted_app_is_watched)
- HEAD: accepted with GET, alone, by Starlette, in mounted apps; refused, redirected, streamed, crashed -> [19_head](projects/19_head)
- Behind a proxy that removes /api/v1, or that keeps it -> [20_root_path](projects/20_root_path)
- The server is started with a root path -> [21_root_path_of_the_server](projects/21_root_path_of_the_server)
- Several routes could answer: the one that does is said, also when a middleware refuses before it -> [22_which_route](projects/22_which_route)
- FastAPI, its router and its routes replaced by the team's own classes -> [23_own_classes](projects/23_own_classes)
- app = MyLayer(app): what the layer answers alone is not listed, what it passes on is -> [24_layer_around_the_app](projects/24_layer_around_the_app)
- debug=True: the page of a crash may only gain the layers of OpenHood -> [25_debug_page](projects/25_debug_page)
- The app calls itself while it starts -> [26_request_before_the_first_visitor](projects/26_request_before_the_first_visitor)
- A FastAPI app mounted inside a middleware: mount('/shop', GZipMiddleware(shop)) -> [27_mounted_behind_a_layer](projects/27_mounted_behind_a_layer)
- A middleware or a route gives up waiting: the work is cancelled, the visitor receives another answer -> [28_time_limit](projects/28_time_limit)
- Middlewares, added after openhood(app), that pass on another path, method, body or root path, or try two addresses; refused after a change of path: not listed, a known limit -> [29_changed_requests](projects/29_changed_requests)
- WebSockets answered, refused or crashed by a middleware added after openhood(app); long talks; left before the answer -> [30_websockets_and_middlewares](projects/30_websockets_and_middlewares)
- What the app sees when its work is cancelled, crashes, or loses its visitor: the same with and without OpenHood -> [31_what_the_app_sees](projects/31_what_the_app_sees)
- app.user_middleware is the same once the app runs, in the app and in a mounted app -> [32_list_of_middlewares](projects/32_list_of_middlewares)
- Hundreds of routes added while the app runs, at once and one by one -> [33_many_new_routes](projects/33_many_new_routes)
- The same parameter name in a mount and in its route -> [34_same_parameter_name](projects/34_same_parameter_name)
- The same address again and again: unknown, then a route, then unknown again -> [35_same_address_again](projects/35_same_address_again)

## Several apps in one process

- Two twin apps that share a router, a function and a mounted app, in one loop or in two threads: each list has only its own requests -> [run.py](several_apps/run.py)
- An app and the app mounted in it are both watched: each has its list -> [app.py](several_apps/app.py)

## Called too late

- `openhood(app)` in the lifespan or during a request: an error says to call it before the start -> [late_call](late_call)

## Volume and restart ([code](volume_set.py))

- 2,000 requests inside the app at the same moment: listed + lost = sent -> [volume](volume)
- 6,000 as fast as possible on 1 worker: same sum, no answer mixed with another -> [volume](volume)
- 9,000 on 3 workers: every dashboard shows the same list, each worker counts its own lost -> [volume](volume)
- 300 on 3 workers: none lost -> [volume](volume)
- 10,400 requests: the last 10,000 are kept, up to 100 more -> [volume](volume)
- Stop, Ctrl-C, with 1 or 3 workers: what was answered is listed after a restart, once -> [volume](volume)
- Server killed: what was listed is still there -> [volume](volume)

## Not tested

- hypercorn and granian: a WebSocket that only sends (project 19), it never ends there.
- granian: the status of a request that crashed and the header `Connection`, the server chooses them. Project 52, granian cannot start it.
- HTTP/2, HTTP/3, TLS, Unix sockets, gunicorn, `--reload`, Windows.
- A layer around the app that changes the status or calls the app twice.
- An address that is a route, sent by a middleware to another route: the spec does not say which one to list.
- A route without a path, written by hand (project 85).
- The status listed for a visitor who left before any answer.
- A request cancelled by the server itself while it stops.
- `total` and `failed`, and the pages of the dashboard.
