# Options

This page lists the arguments of `openhood(app)` and the environment variables that control OpenHood.

```python
openhood(app, port=8770, host="127.0.0.1", root=None, enabled=True, save=True)
```

| Option | Default | Use it to |
|---|---|---|
| `port` | `8770` | Serve the dashboard on another port. If the port is taken, a free one is used and printed. |
| `host` | `"127.0.0.1"` | Reach the dashboard from another machine or a container: `"0.0.0.0"`. |
| `root` | the project's folder | Set which folder is your project, if OpenHood guesses wrong. |
| `enabled` | `True` | Turn OpenHood off from your code. |
| `save` | `True` | Keep runs in memory only. They are gone when the app stops. |

## Which folder is my project?

Usually the closest folder above the file that calls `openhood(app)` holding `pyproject.toml`, `.git`, `setup.py` or `requirements.txt`.

Only functions from files in that folder are shown. Libraries are not, even if installed inside it.

## Turn it off

| How | When |
|---|---|
| `OPENHOOD=0` in the environment | Without touching the code, for example in one environment only. |
| `openhood(app, enabled=False)` | From your own settings. |
| Under pytest | Off by default. `OPENHOOD=1` turns it on. |

When off, `openhood(app)` does nothing: no dashboard, no recording, no cost.

## Environment variables

| Variable | Effect |
|---|---|
| `OPENHOOD` | `0`, `false`, `off`, `no`: off. `1`, `true`, `on`, `yes`: on, also under pytest. |
| `OPENHOOD_DATA` | The folder for saved runs. See [Where runs are stored](data.md). |
