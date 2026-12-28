# Release notes

The changes in each version of OpenHood.

## 0.3.0

- Requires FastAPI 0.143.5 or later. `pip` updates an older one when it installs OpenHood.
- Removed: `OPENHOOD=0` and `OPENHOOD=1` in the environment. **If you use `OPENHOOD=0` on a server, OpenHood starts there after the upgrade**: call it from your own settings, `if settings.debug: openhood(app)`.
- Removed: `openhood(app, enabled=False)`. Use `if ...: openhood(app)`.
- Removed: `openhood(app, save=False)`. To keep no run after a restart, set `OPENHOOD_DATA` to a temporary folder.
- Removed: the command `openhood /path`, which showed a project without running it. Use `openhood(app)`.
- `openhood(app)` called twice on the same app: one dashboard. The second call is ignored, with a message.
- `root` must be a folder that exists.
- Two apps created in the same file have separate runs.
- Fixed: when the app and the dashboard were given the same port, the app did not start.
- Fixed: the app did not start when nothing reads what it prints.
- Fixed: `host="::1"` and `host="::"` never opened the dashboard.
- With `host="0.0.0.0"` and the port taken, the dashboard does not start and the reason is printed. It used another port, which a container does not publish.
- The dashboard opens as soon as the app has started. The project's code is no longer read at start, and Jedi is no longer installed.
- API: the name of a model no longer opens a panel with its code. The schemas are unchanged.
- The name, the routes and their documentation come from the running app, not from the source files. Names, versions and tags computed by the code are now right.
- Routes that come from a library, such as a ready-made login router, are listed and their runs saved. FastAPI's own pages (`/docs`, `/redoc`, `/openapi.json`) are not.
- API: when the OpenAPI document cannot be made, the page shows the reason.
- A secret sent in a request (header, cookie, address, form or JSON body) is also hidden where the answer repeats it.
- Runs of a route that accepts any method are saved.
- Routes that are not in the OpenAPI document show their parameters, not their responses. A WebSocket route shows no router tag: FastAPI does not keep it.
- Functions are learned when they run. The project's files are no longer listed or saved at start.
- A route added while the app runs is recorded with its functions.
- Fixed: routes whose handler is a class were not listed, and their requests were not recorded.
- Fixed: with a custom `app.openapi`, opening the dashboard could keep routes added later out of the app's documentation.
- Fixed: when several functions of one file have the same name, adding one above another mixed their runs.
- The code of a function in its panel comes from the function that ran. It is also shown for files created after the start.
- Map: after a function is changed, its previous calls are hidden until the new code makes them.
- Fixed: adding or removing an `@overload` above a function hid its calls on the Map until the next run.
- Fixed: a property and its setter were one card in Runs and Compare.
- Fixed: warnings about the project's code, such as an invalid escape sequence, were printed again and again.
- Fixed: values that match `*args: int`, `**kwargs: int` or `-> Self` were marked as new.
- Fixed: the line of a function was not known in a file that starts with a byte order mark.
- Fixed: a request sent from the dashboard with a header that cannot be encoded, such as `€`, never ended.
- Fixed: a route handled by a class showed `Messages` as its input and output in Runs.
- Fixed: when another program held the file of runs at start, some pages of the dashboard got no answer.
- Fixed: the dashboard accepts any text as the body of a route made without FastAPI.
- Fixed: a wrong `port`, such as text or a number too high, stopped the app from starting. The app now runs without the dashboard, and the reason is printed.
- Fixed: with a relative `OPENHOOD_DATA`, the dashboard could not read the runs.
- Fixed: nothing was recorded when the project was loaded through a symbolic link.
- Fixed: when runs could no longer be saved, because the disk was full or the file deleted, the dashboard did not give the reason.
- Fixed: on a slow disk, runs were lost when the app stopped. The runs that wait are now written together.
- Fixed: when the dashboard could not answer, it closed the connection. It now gives the reason.

**Requests**

- `openhood(app)` must be called before the app starts. Later, it raises an error.
- Fixed: requests answered by a middleware added after `openhood(app)`, and `HEAD` requests, were missed.
- Fixed: the route was wrong when one function serves two similar addresses.
- The status shown is the one the client received.

**Functions**

- A request that calls many functions takes longer to follow: about 37 ms for 1,000 calls, 30 ms with 0.2.0.
- Fixed: functions were missing, or in the graph of another request, when threads or workers were shared between requests.
- Fixed: an input that raises when it is read made the whole run disappear.
- Fixed: some secrets were shown: after a line end, in a cookie, or as the key of a dictionary.

**Saving**

- Saving a run takes about half the time.
- Fixed: runs were lost under many requests, and while the disk was full or the file locked. They now wait in memory.
- Fixed: `?q=a&q=b` kept only `b`.

**Dashboard**

- Runs: one error and one address per row, then how many others.
- Fixed: runs were missing from the list after more than 100 requests between two updates, and new runs moved what was being read.
- Fixed: on the Map, a long error name covered the address of the same function, and the panel of a function used by two routes mixed both.
- Fixed: `6.0` was shown as `6`, large numbers lost their last digits, and a long answer was cut without saying so.
- The pages keep their content when the app stops, and catch up when it is back.

## 0.2.0

First release on PyPI.

- Overview, API, Map and Runs views.
- Runs saved in SQLite, outside the project.
- Compare two runs.
- Secrets hidden by name and by form.

## Licence

MIT. The dashboard includes the IBM Plex fonts, under the SIL Open Font License 1.1.
