# What is tested: reading the app

Each project is a small FastAPI app with its right answers written by hand in `expected.json`. It is started on a real server, without openhood and then with it, and what openhood reads is compared with the answers.

- **Projects 51 to 90**: name, version, summary, description and tags of the app; for every route: method, path, function, file, line, summary, description, tags, deprecated, hidden, parameters. No route may be missing or extra.
- **Projects 01 to 50**: method, path, function and file of every route, nothing missing or extra. Their parameters and lines have no written answer.
- **For all**: the app's own OpenAPI document must stay the same, before and after the page is opened, and the app must stop as it does without openhood. For 51 to 90, the simple GET answers must stay the same too.
- **Totals**: 88 projects. 51 to 90: 40 projects, 256 routes. 01 to 50: 48 projects, 289 labelled routes, 288 compared, see `19_routes_without_decorators`. Numbers 11 and 12 are not used.

**[page]** after a link: the project's page is also opened in a headless browser (14 projects, 146 routes). The titles, groups, routes, forms, marks, schemas and filter are checked there.

In `expected.json`, `{"any": true}` accepts any value and `{"any_of": [...]}` accepts one of several.

# Projects 51 to 90 (40)

## Setup (12)

- **A library room app where `openhood(app)` is called before any of its 4 routes exist: checks that routes and a router added after the line are read.** → [51_line_before_routes](projects/51_line_before_routes)
- **A greenhouse app with 3 routes, created two folders below its `requirements.txt` and started from another folder: checks that the project's folder is found and file paths start from it.** → [52_requirements_root](projects/52_requirements_root)
- **A parcel locker app in a `src/` folder with a `setup.py`, relative imports and 2 routes: checks that file paths include `src/`.** → [53_src_layout](projects/53_src_layout)
- **Two backends in one repository, with 3 routes in all: one uses a shared package next to it, the other only its own code. Checks that the project's folder is the repository for the first and its own folder for the second.** → [54_monorepo](projects/54_monorepo)
- **A public app and a studio app in one process, each with its own call and port, with 4 routes in all: checks that there are two pages, and that `/status`, present in both, is not mixed up.** → [55_two_apps_one_process](projects/55_two_apps_one_process)
- **A museum app built by a function from environment settings, with 2 routes: checks the computed title, version, description and default value, and that a route behind a false condition is not listed.** → [56_factory_settings](projects/56_factory_settings)
- **A weather app made from a subclass of FastAPI, with 5 routes, three of them added when the app starts: checks the late routes, a method used as a handler and functions made in a loop.** → [57_subclass_and_startup](projects/57_subclass_and_startup)
- **A notebook app with 3 routes at the start, then routes added and removed by requests while it runs: checks that each reload shows the current routes, and that the app's own document stays right.** → [58_plugins_added_later](projects/58_plugins_added_later)
- **A fares app with 2 routes, a `root_path`, four middlewares and `openhood(app)` called twice: checks that answers do not change, and that there is one page and one message. The root path FastAPI adds to `servers` is left out of the comparison.** → [59_behind_a_proxy](projects/59_behind_a_proxy)
- **An airport app with 1 route, wrapped in a middleware, with the root path given to the server: checks that the app inside the wrapper is read. The root path in `servers` is left out here too.** → [60_root_path_from_server](projects/60_root_path_from_server)
- **A farm app with 1 route, in a `backend/` folder that has its own `pyproject.toml`, and `root=` set to the folder above: checks that the given folder wins.** → [61_root_given](projects/61_root_given)
- **A kitchen app with 1 route and no project file at all: checks that the folder it was started from is used.** → [62_no_marker](projects/62_no_marker)

## Information about the app (5)

- **An observatory app with 5 routes and every field filled in: accents, emoji, Japanese, a long description, HTML in texts, and tags declared, unused or not declared. Checks that texts arrive unchanged and HTML is never run.** → [64_full_card](projects/64_full_card) [page]
- **The smallest app, `FastAPI()` with 1 route: checks FastAPI's default name, version and description.** → [65_nothing_given](projects/65_nothing_given)
- **A deliveries app with 2 routes whose team rewrites the OpenAPI document: checks that the title comes from the app, and that a webhook, a callback and a path written only in the document are not listed as routes.** → [66_custom_document](projects/66_custom_document)
- **A handbook app with 4 routes, Swagger moved to other addresses, and its own `/docs`, `/redoc` and `/openapi.json`: checks that the developer's pages are listed and FastAPI's are not.** → [67_docs_elsewhere](projects/67_docs_elsewhere) [page]
- **A vault app with 3 routes and documentation turned off, plus a mounted app with its own `/docs`: checks that routes are still read without a served document.** → [68_docs_disabled](projects/68_docs_disabled)

## Routes (8)

- **A campus app with routers inside routers, included in two versions and once hidden, for 10 routes: checks full paths, and the tags, deprecated marks and dependencies that come from each level.** → [69_prefixes_at_every_level](projects/69_prefixes_at_every_level) [page]
- **A file store with 15 routes: several methods on one route, `HEAD` alone, typed path parameters, a final slash or none, and the same route written twice. Checks one line per method and that both twins are listed.** → [70_methods_and_converters](projects/70_methods_and_converters)
- **A sensors app with 7 routes made in a loop or under conditions: checks renamed functions, a lambda, `functools.partial`, a function without a file, and that unused routes are left out. For the partials, the expected description is Python's own text about `partial`, not the function's docstring.** → [71_loops_and_conditions](projects/71_loops_and_conditions) [page]
- **A card game with 7 routes: WebSockets with parameters, a Starlette WebSocket, hidden and deprecated routes. Checks their marks, parameters and descriptions, and a path shared by HTTP and WebSocket.** → [72_websockets_hidden_deprecated](projects/72_websockets_hidden_deprecated) [page]
- **A city app with FastAPI and Starlette apps mounted inside it, some of them several times, for 15 routes: checks full paths, and that static files, a raw ASGI app and the mounted apps' docs are left out.** → [73_mounted_apps](projects/73_mounted_apps) [page]
- **A press app with 2 routes, one of them in an app that answers only for another host name: checks that this route is listed too.** → [74_hosts](projects/74_hosts)
- **A bank app with 16 routes handled by decorated functions, partials, methods, a class, a callable object and generators: checks which function, file and line are shown. For the partials, the expected description is Python's own text about `partial`.** → [75_shapes_of_handlers](projects/75_shapes_of_handlers)
- **A forum app with 4 routes, two of them from an installed login library and one handled by a FastAPI function: checks that library functions show their module name, not a project file.** → [76_library_routers](projects/76_library_routers)

## Parameters (6)

- **A hotel app with 2 routes that ask for path, query, header and cookie values in old and new style: checks names with aliases, types, defaults and which ones are required.** → [77_every_kind_of_parameter](projects/77_every_kind_of_parameter)
- **A job board with 5 routes whose query, headers, cookies or form are Pydantic models: checks that each field is one parameter, also for an optional model or one asked by a dependency.** → [78_models_of_parameters](projects/78_models_of_parameters)
- **A photo app with 6 routes that receive forms and files: checks the form's media type, and optional, repeated and renamed fields.** → [79_forms_and_files](projects/79_forms_and_files) [page]
- **A recipes app with 16 routes, one for each kind of JSON body: single and several models, lists, unions, generics, dataclasses, plain values. Checks each body's type, default and required mark.** → [80_json_bodies](projects/80_json_bodies) [page]
- **A truck fleet app with 5 routes and dependencies on the app, the router, the routes and other dependencies: checks that what they ask for is listed, once each.** → [81_dependencies](projects/81_dependencies)
- **A notary app with 5 routes protected by OAuth2, API keys, bearer or basic login: checks the login form's fields, and that `Request`, scopes and security schemes are not listed as parameters.** → [82_security](projects/82_security) [page]

## Problems (4)

- **A kiosk app with 0 routes, whose `root=` folder does not exist: checks that the call fails with an error about `root`.** → [63_root_missing](projects/63_root_missing)
- **An alarms app with 3 routes, one with a body type that OpenAPI cannot describe: checks that all routes are still listed and the reason is given.** → [83_type_without_schema](projects/83_type_without_schema) [page]
- **A tides app with 1 route, whose own document function fails on a missing file: checks that the route is still listed and the reason is given.** → [84_document_that_fails](projects/84_document_that_fails)
- **A zoo app with 6 routes next to a route object without path or function: checks that this object, a default that cannot be printed, and infinite numbers do not hide the other routes.** → [85_strange_neighbours](projects/85_strange_neighbours)

## Large apps (5)

- **A clinic app with 18 routes: a shared function that makes routes, nested routers, uploads, a WebSocket and a mounted app. Checks the order of the tags, and that functions made in one file for two routers are placed right.** → [86_clinic_platform](projects/86_clinic_platform) [page]
- **A chat backend with agents, in a `src/` folder, with 16 routes: checks handlers inherited from a base class, features turned on or off, and routes named after an environment variable.** → [87_chat_agents](projects/87_chat_agents) [page]
- **A shop with a storefront and a back office on shared code, with 18 routes in all: checks that each page shows its own app, and that camelCase names and types chosen while the code runs are right.** → [88_shop_two_backends](projects/88_shop_two_backends) [page]
- **A logistics gateway with 16 routes, most of them declared in a table and added in one place, plus Starlette routes: checks that each route shows the file where its function is written, not where it is added.** → [89_logistics_gateway](projects/89_logistics_gateway)
- **A course site with 16 routes, built from controller classes, with `openhood` called inside the app's own class: checks inherited and replaced methods, routes added at the start, and a function used on two paths.** → [90_course_site](projects/90_course_site) [page]

# Projects 01 to 50 (48)

These do not call openhood themselves. A small launcher outside the project adds it. Libraries that are not installed are replaced by empty stand-ins.

## Setup (14)

- **A bookmarks app in one file, with 5 routes: the simplest case.** → [01_single_file](projects/01_single_file)
- **A clinic package with routers in separate files and 6 routes: checks prefixes given on the router and when it is included.** → [02_package_routers](projects/02_package_routers)
- **A helpdesk app built by a function that is called when the module loads, with 4 routes: checks the routes of its routers and the one written inside the function.** → [03_app_factory](projects/03_app_factory)
- **A parcel tracking app with 3 routes, built by a function that the project never calls: the launcher calls it, and its routes must be read.** → [04_factory_not_called](projects/04_factory_not_called)
- **A weather app created inside a class, with 4 routes: checks methods and a nested function used as handlers.** → [05_app_in_class](projects/05_app_in_class)
- **An invoicing app with 5 routes added by helper functions in several files: checks that each handler shows the file where it is written.** → [06_register_helpers](projects/06_register_helpers)
- **A fleet app in a `src/` folder, with 4 routes: checks that file paths include `src/`.** → [07_src_layout](projects/07_src_layout)
- **A public app and an admin app of one library, started separately, with 6 routes in all: checks that each one shows only its own routes.** → [08_two_apps](projects/08_two_apps)
- **A payments app with 4 routes, replaced in its module by a middleware around it: checks that the wrapped app is read.** → [09_asgi_wrapped_app](projects/09_asgi_wrapped_app)
- **A hotel app with an empty router and 0 routes: checks that nothing is invented.** → [10_app_without_routes](projects/10_app_without_routes)
- **A search app and its back office, started separately, with 6 routes in all: checks two apps that prepare their objects when they start.** → [31_lifespan_state](projects/31_lifespan_state)
- **A wallet app with 4 routes, several middlewares and error handlers: checks that these do not appear as routes.** → [32_middleware_and_errors](projects/32_middleware_and_errors)
- **A car park app made from a subclass of FastAPI that adds its own 4 routes: checks a method of the app used as a handler.** → [49_fastapi_subclass](projects/49_fastapi_subclass)
- **A bakery shop app and a kitchen app, started separately, with 5 routes in all: checks that `/health`, present in both, shows the right file in each.** → [50_same_path_two_apps](projects/50_same_path_two_apps)

## Routes (13)

- **A warehouse app with routers nested three levels deep and 7 routes: checks full paths, with parameters inside the prefixes.** → [13_nested_routers](projects/13_nested_routers)
- **A billing app that includes one router under `/v1` and `/v2`, with 7 routes: checks that both versions are listed.** → [14_versioned_router](projects/14_versioned_router)
- **A cinema app made of apps mounted inside each other, with 8 routes: checks full paths, and that static files are left out.** → [15_mounted_apps](projects/15_mounted_apps)
- **A gym app that includes its routers in loops, with 6 routes: checks prefixes built in the loop.** → [16_routers_in_loop](projects/16_routers_in_loop)
- **An assistant app whose routers pass through several packages under other names, with 6 routes: checks that the handler's own file is shown.** → [17_reexported_routers](projects/17_reexported_routers)
- **A vet clinic app where one function builds the router of each kind of thing, with 8 routes: checks handlers that share the same name and file.** → [18_router_factory](projects/18_router_factory)
- **A weather station with 12 routes added by function calls, without decorators. Its labels list `HEAD` next to `GET` on one route; the spec leaves that `HEAD` out, so 11 are compared.** → [19_routes_without_decorators](projects/19_routes_without_decorators)
- **An auction app with 6 routes, two of them WebSockets: checks a WebSocket and a `GET` on the same path.** → [20_websockets_and_http](projects/20_websockets_and_http)
- **A travel app with 10 routes whose paths come from constants, settings, enums and f-strings: checks the final paths.** → [21_paths_from_constants](projects/21_paths_from_constants)
- **A helpdesk app with 9 routes handled by methods of controller and service objects: checks the method and its file.** → [22_class_based_handlers](projects/22_class_based_handlers)
- **A bank app with 6 routes behind the team's own decorators: checks that the original function is shown, not the wrapper.** → [23_decorated_handlers](projects/23_decorated_handlers)
- **A food delivery app with 5 routes and optional routers: checks that a router turned off, one never included and a debug route are not listed.** → [24_conditional_routers](projects/24_conditional_routers)
- **A holiday rentals app with 7 routes, two of them made with `functools.partial` from one function: checks that this function is shown for both.** → [34_functions_as_arguments](projects/34_functions_as_arguments)

## Everyday backends (21)

These were written to test other things, such as what the code does behind a route. Here, only their list of routes is checked.

- **A clinic app in three layers, with 6 routes in two routers: checks that the handler is shown, not the service behind it.** → [25_clinic_layers](projects/25_clinic_layers)
- **A document archive with 7 routes and long chains of dependencies: checks that dependencies do not appear as routes or handlers.** → [26_dependency_chains](projects/26_dependency_chains)
- **A shipping app with 4 routes over abstract carrier classes: checks that the route's function is shown, not a carrier's method.** → [27_abstract_carriers](projects/27_abstract_carriers)
- **A translation app with 3 routes, whose engine is chosen from settings: checks a plain list of routes.** → [28_protocol_from_settings](projects/28_protocol_from_settings)
- **A billing webhooks app with 4 routes and its own `@register` decorator: checks that registered event functions are not listed as routes.** → [29_handler_registry](projects/29_handler_registry)
- **A podcast app with 5 routes that start background work: checks that background functions are not listed.** → [30_background_work](projects/30_background_work)
- **A call center app with 5 routes that stream answers and files, held in a variable called `api`: checks that the name of the variable does not matter.** → [33_streaming_generators](projects/33_streaming_generators)
- **A support app with 5 routes and many branches in its code: checks a plain list of routes, one of whose handlers calls another.** → [35_branching_triage](projects/35_branching_triage)
- **A bill of materials app with 6 routes, recursion and circular imports: checks a plain list of routes.** → [36_recursion_and_special_methods](projects/36_recursion_and_special_methods)
- **A support assistant that calls OpenAI and Anthropic, with 8 routes in two routers: checks paths and files.** → [37_direct_llm_sdks](projects/37_direct_llm_sdks)
- **A resume screening app on LangChain, with 8 routes in one router: checks paths and files.** → [38_langchain_chains](projects/38_langchain_chains)
- **A claims app on LangGraph, with 6 routes: checks paths that look like files, such as `/graph.png`.** → [39_langgraph_claims](projects/39_langgraph_claims)
- **An employee handbook app that answers from documents, with 5 routes in two routers, one with a prefix and one without: checks paths and files.** → [40_rag_handbook](projects/40_rag_handbook)
- **A parcel depot on PostgreSQL, with 7 routes in three routers: checks paths and files.** → [41_postgres_drivers](projects/41_postgres_drivers)
- **A clinic app on SQLAlchemy, with 7 routes in two routers: checks paths and files.** → [42_clinic_orm](projects/42_clinic_orm)
- **A trip planner that calls partners over HTTP, with 8 routes in two routers: checks that an HTTP client's own `mount` is not taken for a mounted app.** → [43_http_clients](projects/43_http_clients)
- **A video app with Redis, Celery and Kafka, with 6 routes in two routers: checks that background jobs are not listed.** → [44_redis_celery_kafka](projects/44_redis_celery_kafka)
- **A concert box office with files, mail and payments, with 10 routes: checks two routers and one route added by a function call.** → [45_s3_mail_payments](projects/45_s3_mail_payments)
- **An operations assistant with MCP tools and 8 routes, one of them a WebSocket: checks that tools are not listed as routes.** → [46_mcp_tool_loop](projects/46_mcp_tool_loop)
- **A board game club that keeps everything in memory, with 7 routes in three routers: checks paths and files.** → [47_everything_in_process](projects/47_everything_in_process)
- **A contract review platform built by a function, with 7 routes in three routers: checks prefixes with a parameter inside.** → [48_contract_review_platform](projects/48_contract_review_platform)

# Not tested

- Tested in [`setup/test_setup.py`](setup/test_setup.py) instead: `host="0.0.0.0"`, a port already taken, `openhood(app)` called twice, a wrong `root`, no page under pytest.
- Windows, other versions of FastAPI, Python before 3.12.
- Stopping with Ctrl+C, several workers, and `--reload`.
- Parameters, lines, summaries and tags of projects 01 to 50.
- On the page: the content of the examples, the types and defaults of the parameters, and the "Run" button.
- Two readings at the same time, and apps with hundreds of routes.
