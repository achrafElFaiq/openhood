# Options

This page lists the arguments of `openhood(app)` and the environment variables that control OpenHood.

```python
openhood(app, port=8770, host="127.0.0.1", root=None)
```

Call it before the app starts. Later, it raises an error.

| Option | Default | Use it to |
|---|---|---|
| `port` | `8770` | Serve the dashboard on another port. If the port is taken, a free one is used and printed. With `host="0.0.0.0"`, the dashboard does not start and the reason is printed: a container would not publish another port. |
| `host` | `"127.0.0.1"` | Reach the dashboard from another machine or a container: `"0.0.0.0"`. |
| `root` | the project's folder | Set which folder is your project, if OpenHood guesses wrong. A folder that does not exist is an error. |

## Which folder is my project?

Usually the closest folder above the file that calls `openhood(app)` holding `pyproject.toml`, `.git`, `setup.py` or `requirements.txt`.

Only functions from files in that folder are shown. Libraries are not, even if installed inside it.

## Only on your machine

OpenHood runs wherever `openhood(app)` is called. To have it in one environment only, call it from your own settings:

```python
if settings.debug:
    openhood(app)
```

Under pytest, `openhood(app)` does nothing: no dashboard, no recording, no cost.

## Environment variable

| Variable | Effect |
|---|---|
| `OPENHOOD_DATA` | The folder for saved runs. See [Where runs are stored](data.md). |
