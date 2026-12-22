# What must be tested

Filled while reading the code, part by part. A line is ticked when a test for it exists and passes.

## Initialisation: `openhood(app)` and the start of the server

### In place or not
- [ ] Normal call: in place, no file read, no port opened
- [ ] `OPENHOOD=0`: not in place
- [ ] Under pytest: not in place; with `OPENHOOD=1`: in place
- [ ] `OPENHOOD=flase` (typo): in place, with a warning
- [ ] Called twice on the same app: one dashboard
- [ ] `root` does not exist, or is a file: clear error
- [ ] `enabled` and `save` are refused (#8)
- [ ] A middleware added after `openhood(app)` that refuses a request: not seen, and documented

### Reading the app
- [ ] Name, version and description
- [ ] Routes added after `openhood(app)`, in routers, in mounted apps
- [ ] WebSocket routes, and routes hidden from OpenAPI
- [ ] No route at all
- [ ] `app.openapi()` fails: the routes are still listed
- [ ] The function of a route is a lambda, a `partial` or an object

### Starting
- [ ] Port taken: another port, printed
- [ ] Port taken with `host="0.0.0.0"`: no dashboard, clear message, the app runs
- [ ] Server without startup events: starts at the first request
- [ ] Several workers; two apps in one process: every run saved once
- [ ] Folder that cannot be written, damaged database: the app runs, the reason is shown
- [ ] Request in the first instant: recorded with its functions
- [ ] The server stops: the runs that wait are saved

### Which functions are recorded
- [ ] A function of the project: yes. Of a library: no
- [ ] `.venv` inside the project: no
- [ ] Project reached through a symbolic link; project without `pyproject.toml`: yes
- [ ] Function created with `exec`: no, and no crash

### Noting a function when it first runs (#7)
- [ ] Moved, or comment changed: same version. Code changed: new version
- [ ] A property and its setter: two functions
- [ ] The same new function in 20 requests at once: noted once
- [ ] Deleted function: leaves the Map
- [ ] Python upgrade; database of an earlier version

### Always
- [ ] The app gives the same answers with and without OpenHood
